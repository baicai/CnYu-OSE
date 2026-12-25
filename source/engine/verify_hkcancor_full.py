'''Bounded research-only offline full-recording comparison; no stored audio/text.
Use existing exact public CC BY4 HKCanCor m pair, not the product resident allowlist.
Three contiguous fixed boundaries, identical normalized signal for both arms.
'''
import base64, ctypes, hashlib, json, subprocess, sys, threading, time
from pathlib import Path
import os
from verify_local_engine import normalize, edit, memory_floor

ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data'/'workspace'/'cantonese-hkcancor-20261225'
OCTOP=Path.home()/'.octop-demo'
MODEL=OCTOP/'speech-models'/'sensevoice-int8'
AUDIO_SHA='dcc6410ca7b26eefd1d828e3dccfa9cc9d00247af3dd44b8143a57c961f4905f'
REF_SHA='9c5dda13013ec98607637f854e0399dd068e0a2fdf7e57496ba6dac343c3fb23'
MODEL_SHA='c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51'
TOKENS_SHA='f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc'
def sha(b):return hashlib.sha256(b).hexdigest()
def filehash(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def mem():
 class P(ctypes.Structure):
  _fields_=[('cb',ctypes.c_ulong),('PageFaultCount',ctypes.c_ulong)]+[(k,ctypes.c_size_t) for k in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage','PrivateUsage')]
 p=P();p.cb=ctypes.sizeof(p)
 ctypes.windll.kernel32.GetCurrentProcess.restype=ctypes.c_void_p
 assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess()),ctypes.byref(p),p.cb)
 return {'peak_ws_mib':round(p.PeakWorkingSetSize/2**20,2),'peak_commit_mib':round(p.PeakPagefileUsage/2**20,2)}
def score(ref,out,mixed):
 a=normalize(ref,mixed);b=normalize(out,mixed)
 return {'reference_units':len(a),'output_units':len(b),'edit_errors':edit(a,b)}
def worker(lang):
 # Model and token pins independently verified by controller and own process.
 import numpy as np
 import sherpa_onnx
 assert lang in ('auto','yue')
 assert filehash(MODEL/'model.int8.onnx')==MODEL_SHA and filehash(MODEL/'tokens.txt')==TOKENS_SHA
 req=json.loads(sys.stdin.read());assert set(req)=={'segments','reference','pcm_sha256'}
 pcm=[base64.b64decode(x,validate=True) for x in req['segments']]
 assert sha(b''.join(pcm))==req['pcm_sha256'] and len(pcm)==3
 assert [len(x)//2 for x in pcm[:2]]==[320000,320000] and 0<len(pcm[2])<30*32000
 memory_floor(6.01)
 t=time.perf_counter()
 r=sherpa_onnx.OfflineRecognizer.from_sense_voice(model=str(MODEL/'model.int8.onnx'),tokens=str(MODEL/'tokens.txt'),num_threads=2,language=lang,use_itn=True,debug=False)
 ready=time.perf_counter()-t;result=[];dt=[];cpu=[]
 for segment in pcm:
  memory_floor(6.01)
  samples=np.frombuffer(segment,dtype='<i2').astype('float32')/32768
  a=time.perf_counter();c=time.process_time()
  stream=r.create_stream()
  stream.accept_waveform(16000,samples);r.decode_stream(stream)
  result.append(str(stream.result.text).strip());dt.append(round((time.perf_counter()-a)*1000,2));cpu.append(round((time.process_time()-c)*1000,2))
  memory_floor(6.01)
 # Whole text only; no segment reference exists. One terminal result per
 # explicit segment decode, joined once in original order.
 out=' '.join(result);ref=req['reference']
 print(json.dumps({'language':lang,'model_ready_ms':round(ready*1000,2),'decode_ms':dt,'cpu_ms':cpu,
   'terminal_segments':len(result),'nonempty_segments':sum(bool(x) for x in result),'full_merged_results':1,
   'cer':score(ref,out,False),'mer':score(ref,out,True),**mem()}),flush=True)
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
  q=json.loads(slot['stdout']);assert q['language']==lang and q['terminal_segments']==3 and q['full_merged_results']==1
  q.update(wall_ms=round((time.monotonic()-start)*1000,2),minimum_available_gib=round(minimum,3));return q
 finally:
  if p.poll() is None:p.kill()
  p.wait(timeout=5);t.join(2)
def verify_full_mpeg_frames():
 # Independent frame-header/byte-coverage proof, no estimate from bitrate
 # metadata. Exact source is CBR MPEG1 Layer III, stereo, no Xing/LAME trim.
 src=(D/'m.mp3').read_bytes();assert sha(src)==AUDIO_SHA and len(src)==351469
 assert src[:3]==b'ID3' and all(x<128 for x in src[6:10])
 size=sum(v<<(7*(3-i)) for i,v in enumerate(src[6:10]))
 p=10+size+(10 if src[5]&16 else 0);assert p==256;n=0
 while p+4<=len(src) and not (src[p:p+3]==b'TAG' and len(src)-p==128):
  x=int.from_bytes(src[p:p+4],'big')
  assert x>>21==0x7ff and (x>>19)&3==3 and (x>>17)&3==1 and (x>>12)&15==3 and (x>>10)&3==0 and (x>>6)&3==0
  length=144000*48//44100+((x>>9)&1);assert p+length<=len(src)
  if not n:
   first=src[p:p+length];assert all(t not in first for t in (b'Xing',b'Info',b'VBRI',b'LAME'))
  n+=1;p+=length
 assert src[p:p+3]==b'TAG' and p+128==len(src) and n==2240
 return {'mpeg_frames':n,'decoded_frames':n*1152,'encoded_coverage_bytes':len(src),'leading_id3v2_bytes':256,'trailing_id3v1_bytes':128}

def main():
 import numpy as np,soundfile as sf,scipy
 from scipy.signal import resample_poly
 assert D.is_dir() and filehash(D/'m.mp3')==AUDIO_SHA and filehash(D/'m_h.txt')==REF_SHA
 assert filehash(MODEL/'model.int8.onnx')==MODEL_SHA and filehash(MODEL/'tokens.txt')==TOKENS_SHA
 lines=(D/'m_h.txt').read_text('big5hkscs').splitlines()
 rows=[x[3:] for x in lines if x.startswith('A:\t')];assert len(rows)==9
 ref=' '.join(rows);assert len(normalize(ref,True))==181
 frame_proof=verify_full_mpeg_frames();info=sf.info(D/'m.mp3');assert info.frames==2594518
 x,sr=sf.read(D/'m.mp3',dtype='float32',always_2d=True);assert (sr,x.shape)==(44100,(frame_proof['decoded_frames'],2))
 # First original channel, fixed polyphase conversion of complete signal.
 # Quantize to the same signed16 mono format as the actual runtime worker.
 y=resample_poly(x[:,0],160,441);clipped=int(np.count_nonzero((y>32767/32768)|(y<-1)))
 q=np.clip(np.rint(y*32768),-32768,32767).astype('<i2');del x,y
 source_frames=[0,882000,1764000,2580480];sample_edges=[0,320000,640000,len(q)]
 assert len(q)==(2580480*160+440)//441 and all(0<b-a<480000 for a,b in zip(sample_edges,sample_edges[1:]))
 pcms=[q[a:b].tobytes() for a,b in zip(sample_edges,sample_edges[1:])]
 assert b''.join(pcms)==q.tobytes()
 payload=json.dumps({'segments':[base64.b64encode(b).decode('ascii') for b in pcms],'reference':ref,'pcm_sha256':sha(q.tobytes())},ensure_ascii=True).encode('ascii')
 result={'source_audio_sha':AUDIO_SHA,'source_ref_sha':REF_SHA,'model_sha':MODEL_SHA,'tokens_sha':TOKENS_SHA,
   'source_frames':source_frames,'resampled_edges':sample_edges,'pcm_sha256':sha(q.tobytes()),'clipped_samples':clipped,
   'metadata_estimated_frames':2594518,'frame_proof':frame_proof,'original_seconds':2580480/44100,'sample_rate':16000,'segments':3,'scipy_version':scipy.__version__,
   'reference_cer_units':len(normalize(ref,False)),'reference_mer_units':181,'arms':[]}
 for lang in ('auto','yue'):
  memory_floor(10)
  result['arms'].append(arm(lang,payload))
 out=ROOT/'doc'/'evidence'/'hkcancor-full-m-20261225.json';assert not out.exists()
 out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
 print(json.dumps(result,ensure_ascii=True))
if __name__=='__main__':
 if len(sys.argv)==3 and sys.argv[1]=='--worker':worker(sys.argv[2])
 elif len(sys.argv)==1:main()
 else:raise SystemExit('fixed experiment only')
