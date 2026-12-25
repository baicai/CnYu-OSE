"""Independent ASCEND topic words, exact existing seven audio hashes, optional
Sherpa per-stream context with identical modified-beam decoder in both arms.
No transcript/audio persisted, no user data, no production settings changed.
"""
import hashlib,json,os,re,subprocess,sys,time,wave,unicodedata
from pathlib import Path
from verify_natural_overlap_voxlock import available,mem,edit,fsha
ROOT=Path(__file__).resolve().parents[2]
BASE=Path(os.environ.get('CNYU_OSE_EXISTING_SAMPLES',r'D:\code\.webcodex-worktrees\tasks-candidate-resume-8d63f92c\Task\.local-test-tmp\asr-baseline-20261224'))
SOURCE=BASE/'ascend-mixed-20261224'
OLD=BASE/'zipformer-98590b7'
D=ROOT/'data'/'workspace'/'frozen-hotwords-20261225'
LEX_SHA='579446aa8408e60a0f01f9014bfaad7914cbd27af2a512cc390e1ca2ea6845d6'
def normalize(s):
    return re.findall(r"[\u3400-\u9fff]|[a-z]+(?:'[a-z]+)?|[0-9]+",unicodedata.normalize('NFKC',s).casefold().replace('\u2019',"'"))
def counts(units,terms):
    return [sum(units[j:j+len(w)]==w for j in range(len(units)-len(w)+1)) for w in terms]
def worker():
    import numpy as np
    import sherpa_onnx as s
    from session import SpeechSession
    assert s.__version__=='2.0.1'
    data=json.loads((ROOT/'doc'/'evidence'/'hotword-topic-lexicon-20261225.json').read_text('utf8'))
    words=data['terms'];assert hashlib.sha256(json.dumps(words,ensure_ascii=True,separators=(',',':')).encode()).hexdigest()==LEX_SHA
    vocab=words[8:];assert len(vocab)==8 and all(re.fullmatch(r'[\u3400-\u9fff]+',w) for w in vocab)
    token_set={x.rsplit(' ',1)[0] for x in (OLD/'tokens.txt').read_text('utf8').splitlines()}
    assert all(c in token_set for w in vocab for c in w)
    for x in json.loads((OLD/'official-manifest.json').read_text('utf-8-sig')):
        p=OLD/x['name'];assert p.stat().st_size==x['size']
        if p.name=='tokens.txt':
            b=p.read_bytes();actual=hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()
        else:actual=fsha(p)
        assert actual==x['etag']
    evidence=json.loads((ROOT/'doc'/'evidence'/'ascend-mixed-20261224-sample-hashes.json').read_text('utf8'))
    mf=SOURCE/'samples.json';assert fsha(mf)==evidence['source_manifest_sha256']
    rows=json.loads(mf.read_text('utf-8-sig'));assert len(rows)==7
    lookup={x['public_row_index']:x['audio_sha256'] for x in evidence['samples']}
    assert {x['row_idx']:x['sha256'] for x in rows}==lookup
    terms=[normalize(x) for x in vocab]
    gold=[counts(normalize(x['text']),terms) for x in rows]
    assert sum(map(sum,gold))==1 and sum(sum(x)>0 for x in gold)==1 and sum(len(normalize(x['text'])) for x in rows)==107
    t=time.perf_counter()
    r=s.OnlineRecognizer.from_transducer(tokens=str(OLD/'tokens.txt'),encoder=str(OLD/'encoder-epoch-99-avg-1.int8.onnx'),decoder=str(OLD/'decoder-epoch-99-avg-1.onnx'),joiner=str(OLD/'joiner-epoch-99-avg-1.int8.onnx'),num_threads=2,sample_rate=16000,feature_dim=80,provider='cpu',enable_endpoint_detection=False,decoding_method='modified_beam_search',max_active_paths=4,hotwords_score=1.5,modeling_unit='cjkchar',debug=False)
    cold=(time.perf_counter()-t)*1000
    class Adapter:
        def __init__(self,bias):self.bias=bias;self.stream=None;self.compute=0.
        def start(self):self.stream=r.create_stream('/'.join(vocab)) if self.bias else r.create_stream()
        def drain(self):
            n=0
            while r.is_ready(self.stream):r.decode_stream(self.stream);n+=1;assert n<500
        def chunk(self,b):
            t=time.perf_counter();self.stream.accept_waveform(16000,np.frombuffer(b,dtype='<i2').astype(np.float32)/32768.0);self.drain();x=r.get_result(self.stream);self.compute+=(time.perf_counter()-t)*1000;return x
        def finish(self):
            t=time.perf_counter();self.stream.input_finished();self.drain();x=r.get_result(self.stream);self.compute+=(time.perf_counter()-t)*1000;return x
        def close(self):self.stream=None
    def run(b,reference,bias,idx):
        a=Adapter(bias);ss=SpeechSession('row%d-%s'%(idx,'hot' if bias else 'base'),a)
        assert ss.start()==[];t=time.perf_counter();events=[]
        for j in range(0,len(b),640):
            c=b[j:j+640];time.sleep(max(0,t+(j+len(c))/32000-time.perf_counter()))
            for e in ss.feed(c):assert e.phase!='error';events.append((time.perf_counter(),e))
        finish=time.perf_counter();terminal=ss.finish();end=time.perf_counter()
        assert len(terminal)==1 and terminal[0].committable and terminal[0].phase=='final' and not any(e.committable for _,e in events)
        out=normalize(terminal[0].text);ps=[(time,normalize(e.text)) for time,e in events if e.phase=='partial']
        stable=next((ms for i,(ms,z) in enumerate(ps) if z and z==out[:len(z)] and all(q[:len(z)]==z for _,q in ps[i:])),None)
        truth=counts(reference,terms);found=counts(out,terms)
        return {'reference_units':len(reference),'mixed_edits':edit(reference,out),'hotword_truth_occurrences':sum(truth),'hotword_matching_occurrences':sum(min(a,b) for a,b in zip(truth,found)),'hotword_extra_occurrences':sum(max(0,b-a) for a,b in zip(truth,found)),'output_units':len(out),'first_nonempty_ms':(ps[0][0]-t)*1000 if ps else None,'first_stable_ms':(stable-t)*1000 if stable is not None else None,'clip_end_to_final_ms':(end-t-len(b)/32000)*1000,'finish_to_final_ms':(end-finish)*1000,'asr_compute_ms':a.compute,'partial_events':len(ps),'committable_final_count':1}
    output=[]
    for i,x in enumerate(rows):
        p=SOURCE/x['file'];assert fsha(p)==x['sha256']==lookup[x['row_idx']]
        with wave.open(str(p),'rb') as w:
            assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,'NONE')
            b=w.readframes(w.getnframes())
        gold=normalize(x['text']);sequence=[False,True] if i%2==0 else [True,False]
        result={}
        for bias in sequence:
            assert available()>=6.01
            result['hotwords' if bias else 'baseline']=run(b,gold,bias,x['row_idx'])
        output.append({'row':x['row_idx'],'sha256':x['sha256'],'seconds':len(b)/32000,'order':['hotwords' if i else 'baseline' for i in sequence],**result})
    result={'scope':'fixed seven original allowed ASCEND public mixed utterances, 8 Chinese terms independently frozen before checking heldout references, one Chinese occurrence and six negative utterances; same model/modified beam4, per-stream context only; no private data, raw text/audio, hardware or generalization','sdk':s.__version__,'lexicon_sha256':LEX_SHA,'decoder':'modified_beam_search','active_paths':4,'hotword_score':1.5,'modeling_unit':'cjkchar','cold_ms':cold,'rows':output}
    (D/'result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result,ensure_ascii=True))
def main():
    assert ROOT.drive.casefold()=='d:' and OLD.drive.casefold()=='d:'
    pre=[]
    for _ in range(3):
        a=available();assert a>=8;pre.append(a);time.sleep(2)
    D.mkdir(exist_ok=True);out=D/'result.json';log=D/'worker.stderr';assert not out.exists() and not log.exists()
    base=Path.home()/'.octop-demo'/'portable';env=os.environ.copy();env.update(PYTHONPATH=str(base/'packages'),PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',TEMP=str(D),TMP=str(D),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
    with log.open('xb') as err:
        p=subprocess.Popen([str(base/'runtime'/'python.exe'),'-B',__file__,'--worker'],cwd=D,env=env,stdout=subprocess.DEVNULL,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        low=min(pre);peak={};deadline=time.monotonic()+190
        try:
            while p.poll() is None:
                a=available();low=min(low,a)
                for k,v in mem(p).items():peak[k]=max(peak.get(k,0),v)
                if a<6.01 or time.monotonic()>deadline:
                    reason='memory_floor' if a<6.01 else 'deadline'
                    (D/'aborted.json').write_text(json.dumps({'reason':reason,'observed_available_gib':a,'min_available_gib':low,'preflight_available_gib':pre,'no_complete_result':not out.exists()},indent=2),encoding='utf8')
                    p.terminate();raise RuntimeError('resource guard stopped')
                time.sleep(.2)
            assert p.returncode==0,'worker failed; narrow stderr only'
        finally:
            if p.poll() is None:p.terminate();p.wait(timeout=5)
    stderr=log.read_text('utf8',errors='replace').casefold()
    assert not any(x in stderr for x in ('encode hotwords failed','failed to encode','skip hotwords','unknown symbol','not in symbol','not found in symbol')),'context word encoding error'
    data=json.loads(out.read_text('utf8'));data.update(preflight_available_gib=pre,min_available_gib=low,resources=peak,monitor_interval_ms=200,hard_stop_gib=6.01,worker_exit=p.returncode,stderr_bytes=log.stat().st_size)
    out.write_text(json.dumps(data,indent=2),encoding='utf8');print(json.dumps(data,ensure_ascii=True))
if __name__=='__main__':worker() if len(sys.argv)==2 and sys.argv[1]=='--worker' else main()
