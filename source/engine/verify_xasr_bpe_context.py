import json,hashlib,os,sys,time,wave,subprocess
from pathlib import Path
from verify_natural_overlap_voxlock import available,mem,edit,fsha
from verify_frozen_hotwords import normalize,counts
ROOT=Path(__file__).resolve().parents[2];D=ROOT/'data/workspace/_tmp/xasr-bpe-context-20261226';MODEL=Path(r'D:\models\CnYu-OSE\x-asr-160ms-zh-en-int8-2026-06-05');SOURCE=Path(r'D:\code\.webcodex-worktrees\tasks-candidate-resume-8d63f92c\Task\.local-test-tmp\asr-baseline-20261224\ascend-mixed-20261224')
TERMS=('BUSINESS','APPLICATIONS');ROWS=(667,1153,1247)
# This is an explicitly reference-derived terminology acceptance test, not blind generalisation.
def worker():
 import numpy as np, sherpa_onnx as s, sentencepiece as sp
 from session import SpeechSession
 assert s.__version__=='2.0.1'
 mf=json.loads((MODEL/'official-manifest.json').read_text('utf8'));assert mf['archive_sha256']=='bdf2c0f2474d34bf479871b0f298c74a6f6bf15f24a492dc5401aa3041811915'
 for x in mf['files']:assert fsha(MODEL/x['name'])==x['sha256'] and (MODEL/x['name']).stat().st_size==x['size']
 p=sp.SentencePieceProcessor(model_file=str(MODEL/'bpe.model'));tokens={v.rsplit(' ',1)[0]:int(v.rsplit(' ',1)[1]) for v in (MODEL/'tokens.txt').read_text('utf8').splitlines()};assert all(tokens.get(p.id_to_piece(i))==i for i in range(p.vocab_size())) and len(tokens)==p.vocab_size()==5000
 assert all(p.unk_id() not in p.encode(w,out_type=int) for w in TERMS)
 vocab=D/'bpe.vocab';vocab.write_text(''.join(f'{p.id_to_piece(i)}\t{p.get_score(i)}\n' for i in range(p.vocab_size())),encoding='utf8')
 e=json.loads((ROOT/'doc/evidence/ascend-mixed-20261224-sample-hashes.json').read_text('utf8'));assert fsha(SOURCE/'samples.json')==e['source_manifest_sha256'];lookup={x['public_row_index']:x['audio_sha256'] for x in e['samples']};rows={x['row_idx']:x for x in json.loads((SOURCE/'samples.json').read_text('utf-8-sig'))};term_units=[normalize(w) for w in TERMS]
 assert [sum(counts(normalize(rows[i]['text']),term_units)) for i in ROWS]==[0,1,1]
 start=time.perf_counter();r=s.OnlineRecognizer.from_transducer(tokens=str(MODEL/'tokens.txt'),encoder=str(MODEL/'encoder.int8.onnx'),decoder=str(MODEL/'decoder.onnx'),joiner=str(MODEL/'joiner.int8.onnx'),num_threads=2,model_type='zipformer2',sample_rate=16000,feature_dim=80,provider='cpu',enable_endpoint_detection=False,decoding_method='modified_beam_search',max_active_paths=4,hotwords_score=1.5,modeling_unit='cjkchar+bpe',bpe_vocab=str(vocab),debug=False);cold=(time.perf_counter()-start)*1000
 class Adapter:
  def __init__(self,bias):self.bias=bias
  def start(self):self.stream=r.create_stream('/'.join(TERMS)) if self.bias else r.create_stream()
  def drain(self):
   n=0
   while r.is_ready(self.stream):
    assert n<32;r.decode_stream(self.stream);n+=1
  def chunk(self,b):self.stream.accept_waveform(16000,np.frombuffer(b,dtype='<i2').astype(np.float32)/32768);self.drain();return r.get_result(self.stream)
  def finish(self):self.stream.input_finished();self.drain();return r.get_result(self.stream)
  def close(self):self.stream=None
 data=[]
 for i,rowid in enumerate(ROWS):
  row=rows[rowid];audio=SOURCE/row['file'];assert fsha(audio)==lookup[rowid]==row['sha256']
  with wave.open(str(audio),'rb') as w:assert (w.getnchannels(),w.getsampwidth(),w.getframerate())==(1,2,16000);pcm=w.readframes(w.getnframes())
  ref=normalize(row['text']);truth=counts(ref,term_units); arms={}
  for bias in ([False,True] if i%2==0 else [True,False]):
   assert available()>=6.01;session=SpeechSession(f'{rowid}-{bias}',Adapter(bias));assert session.start()==[];t=time.perf_counter();events=[]
   for pos in range(0,len(pcm),640):
    b=pcm[pos:pos+640];time.sleep(max(0,t+(pos+len(b))/32000-time.perf_counter()));events.extend((time.perf_counter(),e) for e in session.feed(b))
   fs=time.perf_counter();final=session.finish();end=time.perf_counter();assert len(final)==1 and final[0].committable and final[0].phase=='final' and not any(e.committable for _,e in events)
   out=normalize(final[0].text);ps=[(ms,normalize(e.text)) for ms,e in events if e.phase=='partial'];stable=next((ms for j,(ms,z) in enumerate(ps) if z and z==out[:len(z)] and all(q[:len(z)]==z for _,q in ps[j:])),None);found=counts(out,term_units)
   arms['hot' if bias else 'base']={'units':len(ref),'edits':edit(ref,out),'truth_terms':sum(truth),'caught':sum(min(x,y) for x,y in zip(truth,found)),'extra':sum(max(0,x-y) for x,y in zip(found,truth)),'first_stable_ms':(stable-t)*1000 if stable else None,'finish_ms':(end-fs)*1000,'clip_end_to_final_ms':(end-t-len(pcm)/32000)*1000,'finals':1}
  data.append({'row':rowid,'audio_sha256':lookup[rowid],'arms':arms})
 (D/'result.json').write_text(json.dumps({'scope':'reference-derived targeted English terminology acceptance, 2 positives 1 negative, same existing X-ASR model and original fixed public ASCEND PCM, no audio/transcript output','terms':TERMS,'vocab_sha256':fsha(vocab),'cold_ms':cold,'rows':data},indent=2),encoding='utf8')
if __name__=='__main__':
 if '--worker' in sys.argv:worker();sys.exit()
 pre=[]
 for _ in range(2):
  a=available();pre.append(a);print('PREFLIGHT_GIB',a,flush=True)
  if a<10:print('RESOURCE_GATE_STOP_NO_INFERENCE',flush=True);sys.exit(2)
  time.sleep(2)
 with (D/'stderr.log').open('wb') as err:
  p=subprocess.Popen([sys.executable,'-B',__file__,'--worker'],cwd=D,env=os.environ.copy(),stdout=subprocess.DEVNULL,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
  low=min(pre);peak={};t=time.monotonic()
  try:
   while p.poll() is None:
    low=min(low,available())
    for k,v in mem(p).items():peak[k]=max(peak.get(k,0),v)
    if low<6.01 or time.monotonic()-t>130:raise RuntimeError('guard stopped')
    time.sleep(.2)
   assert p.returncode==0
  finally:
   if p.poll() is None:p.terminate();p.wait(5)
   print('RESOURCE',pre,low,peak,flush=True)
 result=json.loads((D/'result.json').read_text('utf8'));result.update(preflight_gib=pre,min_gib=low,peak=peak,stderr_bytes=(D/'stderr.log').stat().st_size); print(json.dumps(result,ensure_ascii=True));(D/'result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
