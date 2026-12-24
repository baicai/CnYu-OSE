import base64, hashlib,json,os,sys,time,wave
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'source'/'engine'))
from verify_local_engine import Stream,resident,normalize,edit,memory_floor
from verify_natural_vad import MODEL_SHA
from silero_vad import SileroVad
D=Path(sys.argv[1]).resolve();assert D==ROOT/"data"/"workspace"/"natural-meeting-20261225";mode=sys.argv[2];wav=D/'original-channel0-excerpt.wav';meta=json.loads((D/'manifest.json').read_text('utf8'));refs=json.loads((D/'private-local-reference.json').read_text('utf8'));reference=''.join(refs)
sha=lambda b:hashlib.sha256(b).hexdigest();blob=wav.read_bytes();assert sha(blob)==meta['wav_sha256']=='d970a80e4c46e4ffd014bb77b0c84f0c26fe3d10bb048b58e6b071804269e255';
with wave.open(str(wav),'rb') as w: assert (w.getnchannels(),w.getframerate(),w.getsampwidth())==(1,16000,2);pcm=w.readframes(w.getnframes())
assert sha(pcm)==meta['pcm_sha256'];floor=memory_floor(8);time.sleep(2);memory_floor(8);result={'mode':mode,'wav_sha256':sha(blob),'seconds':len(pcm)/32000,'ram_start_gib':round(floor,2)}
if mode=='stream':
 m=Path(os.environ.get('CNYU_OSE_ZIPFORMER_MODEL_DIR',r'D:\code\.webcodex-worktrees\tasks-candidate-resume-8d63f92c\Task\.local-test-tmp\asr-baseline-20261224\zipformer-98590b7'));s=Stream(m,D);t=time.perf_counter();s.start();n=0;first=None
 try:
  for j in range(0,len(pcm),640):
   if j%32000==0:memory_floor(6.01)
   chunk=pcm[j:j+640];target=t+(j+len(chunk))/32000;time.sleep(max(0,target-time.perf_counter()));out=s.chunk(chunk)
   if out and first is None:first=round((time.perf_counter()-t)*1000,2)
  out=s.finish();end=time.perf_counter();a=normalize(reference,False);z=normalize(out,False);result.update(cold_ms=round(s.cold,2),reference_units=len(a),edit_errors=edit(a,z),output_units=len(z),first_nonempty_partial_ms=first,finish_after_audio_ms=round((end-t-len(pcm)/32000)*1000,2));
 finally:s.close()
elif mode=='refiner':
 # Existing standalone FunASR benchmark worker, not a widened resident allowlist.
 import subprocess
 native=ROOT/'data'/'workspace'/'funasr-native-20261224';env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',TEMP=str(D),TMP=str(D),NUMBA_CACHE_DIR=str(D),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2');env.pop('PYTHONPATH',None)
 start=time.perf_counter();p=subprocess.Popen([str(native/'venv'/'Scripts'/'python.exe'),'-B',str(ROOT/'source'/'benchmarks'/'benchmark-native-funasr.py'),'--worker',str(native/'model')],cwd=D,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf8',creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
 try:
  # Bound process time and retain only numerical evidence. The original worker itself verifies model hashes and denies network.
  raw,_=p.communicate(json.dumps({'wavBase64':base64.b64encode(blob).decode()})+'\n',timeout=45);memory_floor(6.01);rows=[json.loads(x) for x in raw.splitlines()];assert p.returncode==0 and len(rows)==2 and rows[0]['ready'] and 'text' in rows[1];resp=rows[1];a=normalize(reference,False);z=normalize(resp['text'],False);result.update(reference_units=len(a),edit_errors=edit(a,z),output_units=len(z),whole_process_ms=round((time.perf_counter()-start)*1000,2),cpu_ms=resp.get('cpu_ms'),worker_other_numeric={k:v for k,v in resp.items() if k!='text' and isinstance(v,(int,float))})
 finally:
  if p.poll() is None:p.terminate();p.wait(timeout=5)
elif mode=='vad':
 model=Path(r'D:\models\CnYu-OSE\silero-vad\v5.0\silero_vad.onnx');assert sha(model.read_bytes())==MODEL_SHA;vad=SileroVad.from_model(model);vad.start();events=[]
 try:
  for j in range(0,len(pcm),640):
   if j%32000==0:memory_floor(6.01)
   events.extend(vad.chunk(pcm[j:j+640]))
  before=len(events);events.extend(vad.finish());segs=[{'start_s':e.start_sample/16000,'end_s':e.end_sample/16000,'emitted_before_finish':i<before} for i,e in enumerate(events) if e.phase=='segment'];truth=[(i['start_s'],i['end_s']) for i in meta['intervals']];covered=sum(max(0,min(b,x['end_s'])-max(a,x['start_s'])) for a,b in truth for x in segs);td=sum(b-a for a,b in truth);det=sum(x['end_s']-x['start_s'] for x in segs);result.update(segments=segs,annotated_speech_s=td,detected_s=det,intersection_s=covered,missed_s=max(0,td-covered),outside_annotation_s=max(0,det-covered))
 finally:vad.close()
(D/(mode+'.json')).write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result,ensure_ascii=True))
