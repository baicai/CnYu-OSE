"""Research-only WeNet offline comparison, exactly two existing public fixtures."""
import base64,json,os,subprocess,sys,threading,time,wave
from pathlib import Path
import verify_hkcancor_full as hk
import verify_fleurs_yue_short as fl
from verify_hkcancor_full import sha,filehash,score,mem,memory_floor
from verify_local_engine import normalize
ROOT=hk.ROOT
MODEL=Path(r'D:\models\CnYu-OSE\wenetspeech-yue-u2pp-conformer-ctc-int8-2025-09-10')
MODEL_SHA='201bfd9e12ec4ac9ee3b23c5e071d9fa2381a8b21df317e2e08a170d6f1f55d3'
TOKENS_SHA='c7750677a1183606d2fd6f16d792e06e70d9843dba8a0c6e23a9dec78e06977a'
ARCHIVE_SHA='8636295785a43538a1b4620f167bcb89c10ce5ebdcee61c72a388738b783f992'
PCM={'hk':'9611defe05b671a97fd4d9442998698f4ebc45d72e16bd3f63c1e1ec04833a26','fl':fl.PCM_SHA}
def worker(kind):
 import numpy as np,sherpa_onnx
 assert kind in PCM and filehash(MODEL/'model.int8.onnx')==MODEL_SHA and filehash(MODEL/'tokens.txt')==TOKENS_SHA
 req=json.loads(sys.stdin.read());assert set(req)=={'segments','reference'}
 pcm=[base64.b64decode(x,validate=True) for x in req['segments']]
 assert sha(b''.join(pcm))==PCM[kind]
 assert [len(x)//2 for x in pcm]==({'hk':[320000,320000,296229],'fl':[116160]}[kind])
 memory_floor(6.01)
 t=time.perf_counter()
 r=sherpa_onnx.OfflineRecognizer.from_wenet_ctc(model=str(MODEL/'model.int8.onnx'),tokens=str(MODEL/'tokens.txt'),num_threads=2,provider='cpu',debug=False)
 ready=time.perf_counter()-t;result=[];dt=[];cpu=[]
 for segment in pcm:
  memory_floor(6.01)
  samples=np.frombuffer(segment,dtype='<i2').astype('float32')/32768
  a=time.perf_counter();c=time.process_time()
  stream=r.create_stream();stream.accept_waveform(16000,samples);r.decode_stream(stream)
  result.append(str(stream.result.text).strip());dt.append(round((time.perf_counter()-a)*1000,2));cpu.append(round((time.process_time()-c)*1000,2))
  memory_floor(6.01)
 out=' '.join(result);ref=req['reference']
 print(json.dumps({'kind':kind,'model_ready_ms':round(ready*1000,2),'decode_ms':dt,'cpu_ms':cpu,'terminal_segments':len(result),'nonempty_segments':sum(bool(x) for x in result),'full_merged_results':1,'cer':score(ref,out,False),'mer':score(ref,out,True),**mem()}),flush=True)
def arm(kind,payload):
 base=hk.OCTOP/'portable';env=os.environ.copy()
 tmp=ROOT/'data'/'workspace'/'_tmp'
 env.update(PYTHONPATH=str(base/'packages'),PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',TEMP=str(tmp),TMP=str(tmp),OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
 p=subprocess.Popen([str(base/'runtime'/'python.exe'),'-B',str(Path(__file__).resolve()),'--worker',kind],cwd=tmp,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
 slot={}
 def read():
  try:slot['stdout'],_=p.communicate(payload)
  except Exception as e:slot['failure']=type(e).__name__
 t=threading.Thread(target=read,daemon=True);start=time.monotonic();minimum=100;t.start()
 try:
  while t.is_alive():
   minimum=min(minimum,memory_floor(6.01))
   if time.monotonic()-start>120:raise RuntimeError('arm deadline')
   t.join(.2)
  assert p.returncode==0 and 'failure' not in slot and len(slot['stdout'].splitlines())==1
  q=json.loads(slot['stdout']);assert q['kind']==kind and q['terminal_segments']==(3 if kind=='hk' else 1) and q['full_merged_results']==1
  q.update(wall_ms=round((time.monotonic()-start)*1000,2),minimum_available_gib=round(minimum,3));return q
 finally:
  if p.poll() is None:p.kill()
  p.wait(timeout=5);t.join(2)
def inputs():
 import numpy as np,soundfile as sf
 from scipy.signal import resample_poly
 assert filehash(hk.D/'m.mp3')==hk.AUDIO_SHA and filehash(hk.D/'m_h.txt')==hk.REF_SHA
 ref=' '.join(x[3:] for x in (hk.D/'m_h.txt').read_text('big5hkscs').splitlines() if x.startswith('A:\t'))
 assert (len(normalize(ref,False)),len(normalize(ref,True)))==(206,181)
 frames=hk.verify_full_mpeg_frames()
 x,sr=sf.read(hk.D/'m.mp3',dtype='float32',always_2d=True);assert (sr,x.shape)==(44100,(frames['decoded_frames'],2))
 y=resample_poly(x[:,0],160,441);q=np.clip(np.rint(y*32768),-32768,32767).astype('<i2')
 assert len(q)==936229 and sha(q.tobytes())==PCM['hk']
 edges=[0,320000,640000,936229]
 yield 'hk',[q[a:b].tobytes() for a,b in zip(edges,edges[1:])],ref
 wav=fl.D/(fl.ID+'.wav');assert filehash(wav)==fl.WAV_SHA
 with wave.open(str(wav),'rb') as w:
  assert (w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getcomptype(),w.getnframes())==(16000,1,2,'NONE',116160)
  pcm=w.readframes(w.getnframes())
 assert sha(pcm)==PCM['fl']
 ref=json.loads((fl.D/'local-reference.json').read_text('utf8'))[fl.ID];assert sha(ref.encode('utf8'))==fl.REF_SHA
 assert (len(normalize(ref,False)),len(normalize(ref,True)))==(25,25)
 yield 'fl',[pcm],ref
def main():
 out=ROOT/'doc'/'evidence'/'wenet-yue-same-sources-20261225.json';assert not out.exists()
 data={'archive_sha':ARCHIVE_SHA,'model_sha':MODEL_SHA,'tokens_sha':TOKENS_SHA,'pcm_sha256':PCM,'threads':2,'runtime':'Sherpa ONNX 2.0.1','arms':[]}
 for kind,pcm,ref in inputs():
  memory_floor(10)
  payload=json.dumps({'segments':[base64.b64encode(b).decode('ascii') for b in pcm],'reference':ref},ensure_ascii=True).encode('ascii')
  data['arms'].append(arm(kind,payload))
  out.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8',newline='\n')
 print(json.dumps(data))
if __name__=='__main__':
 if len(sys.argv)==3 and sys.argv[1]=='--worker':worker(sys.argv[2])
 elif len(sys.argv)==1:main()
 else:raise SystemExit('fixed experiment only')
