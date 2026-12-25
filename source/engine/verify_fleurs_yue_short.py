'''Research-only, one fixed licensed FLEURS extracted Yue sample.
No wave generation, recording, transcript output or product/default changes.
'''
import base64,hashlib,json,os,subprocess,sys,threading,time,wave
from pathlib import Path
from verify_hkcancor_full import MODEL,MODEL_SHA,TOKENS_SHA,OCTOP,score,mem,filehash,memory_floor

ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data'/'workspace'/'fleurs-yue-extracted-20261225'
ID='yue_hant_hk_0000'
WAV_SHA='7ebddd8667298f837382a7010b9cf3f405769834471dc89c8ea37b39a50715b0'
PCM_SHA='0396cd08f04ff96d4f139107086cb09c7b71dd776a28f23382b4e9ec3c88bf3c'
REF_SHA='98d7b80b82b942f658ce28105649f54189ac1ba847fa8ae3f198926877cd884f'
def sha(b):return hashlib.sha256(b).hexdigest()
def worker(lang):
 import numpy as np,sherpa_onnx
 assert lang in ('auto','yue') and filehash(MODEL/'model.int8.onnx')==MODEL_SHA and filehash(MODEL/'tokens.txt')==TOKENS_SHA
 req=json.loads(sys.stdin.read());assert set(req)=={'pcm','reference'}
 pcm=base64.b64decode(req['pcm'],validate=True);assert len(pcm)==116160*2 and sha(pcm)==PCM_SHA
 ref=req['reference'];assert sha(ref.encode('utf8'))==REF_SHA
 memory_floor(6.01)
 t=time.perf_counter()
 r=sherpa_onnx.OfflineRecognizer.from_sense_voice(model=str(MODEL/'model.int8.onnx'),tokens=str(MODEL/'tokens.txt'),num_threads=2,language=lang,use_itn=True,debug=False)
 ready=time.perf_counter()-t
 a=time.perf_counter();c=time.process_time();s=r.create_stream();s.accept_waveform(16000,np.frombuffer(pcm,dtype='<i2').astype('float32')/32768);r.decode_stream(s)
 out=str(s.result.text).strip();dt=time.perf_counter()-a;cpu=time.process_time()-c
 memory_floor(6.01)
 print(json.dumps({'language':lang,'model_ready_ms':round(ready*1000,2),'decode_ms':round(dt*1000,2),'cpu_ms':round(cpu*1000,2),'terminal_results':1,'nonempty_final':bool(out),'cer':score(ref,out,False),'mer':score(ref,out,True),**mem()}),flush=True)
def arm(lang,payload):
 base=OCTOP/'portable';env=os.environ.copy()
 env.update(PYTHONPATH=str(base/'packages'),PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',TEMP=str(D),TMP=str(D),OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
 p=subprocess.Popen([str(base/'runtime'/'python.exe'),'-B',str(Path(__file__).resolve()),'--worker',lang],cwd=D,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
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
  q=json.loads(slot['stdout']);assert q['language']==lang and q['terminal_results']==1
  q.update(wall_ms=round((time.monotonic()-start)*1000,2),minimum_available_gib=round(minimum,3));return q
 finally:
  if p.poll() is None:p.kill()
  p.wait(timeout=5);t.join(2)
def main():
 m=json.loads((D/'manifest.json').read_text('utf8'));assert m['id']==ID and m['wav_sha256']==WAV_SHA and m['reference_sha256']==REF_SHA
 wav=D/(ID+'.wav');assert filehash(wav)==WAV_SHA
 with wave.open(str(wav),'rb') as w:
  assert (w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getcomptype(),w.getnframes())==(16000,1,2,'NONE',116160)
  pcm=w.readframes(w.getnframes());assert sha(pcm)==PCM_SHA
 ref=json.loads((D/'local-reference.json').read_text('utf8'))[ID];assert sha(ref.encode('utf8'))==REF_SHA
 payload=json.dumps({'pcm':base64.b64encode(pcm).decode('ascii'),'reference':ref},ensure_ascii=True).encode('ascii')
 result={'source':m,'model_sha':MODEL_SHA,'tokens_sha':TOKENS_SHA,'arms':[]}
 for lang in ('auto','yue'):
  memory_floor(10)
  result['arms'].append(arm(lang,payload))
 out=ROOT/'doc'/'evidence'/'fleurs-yue-short-20261225.json';assert not out.exists()
 out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8',newline='\n');print(json.dumps(result,ensure_ascii=True))
if __name__=='__main__':
 if len(sys.argv)==3 and sys.argv[1]=='--worker':worker(sys.argv[2])
 elif len(sys.argv)==1:main()
 else:raise SystemExit('fixed experiment only')
