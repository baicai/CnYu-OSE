# Standalone research IPC bridge using the verified vendor C ABI v0.3.45.
import base64,ctypes,json,os,sys,time
from pathlib import Path
d=Path(__file__).resolve().parent
runtime=d/'native-runtime'/'vosk'
dll_dir=os.add_dll_directory(str(runtime))
lib=ctypes.CDLL(str(runtime/'libvosk.dll'))
def fn(name,args,ret):
    f=getattr(lib,name);f.argtypes=args;f.restype=ret;return f
P=ctypes.c_void_p;S=ctypes.c_char_p;I=ctypes.c_int
setlog=fn('vosk_set_log_level',[I],None)
model_new=fn('vosk_model_new',[S],P)
model_free=fn('vosk_model_free',[P],None)
rec_new=fn('vosk_recognizer_new',[P,ctypes.c_float],P)
rec_free=fn('vosk_recognizer_free',[P],None)
accept=fn('vosk_recognizer_accept_waveform',[P,S,I],I)
partial=fn('vosk_recognizer_partial_result',[P],S)
result=fn('vosk_recognizer_result',[P],S)
final=fn('vosk_recognizer_final_result',[P],S)
setlog(-1)
m=model_new(str(d/'model'/'vosk-model-small-cn-0.22').encode('utf-8'))
if not m:raise RuntimeError('model load failed')
def emit(o):print(json.dumps(o,ensure_ascii=True),flush=True)
def decode(data,key):
    r=json.loads(data.decode('utf-8'))
    return r.get(key,'')
r=None;committed=[]
emit({'ready':True,'runtime':'Vosk-0.3.45-native-C-ABI'})
try:
    for line in sys.stdin:
        try:
            t=time.perf_counter();c=time.process_time()
            q=json.loads(line);action=q['action'];count=0
            if action=='start':
                if r:rec_free(r)
                r=rec_new(m,16000)
                if not r:raise RuntimeError('new recognizer failed')
                committed=[];text=''
            elif action=='chunk':
                if not r:raise RuntimeError('no session')
                data=base64.b64decode(q['pcm'],validate=True)
                if len(data)>640 or len(data)%2:raise ValueError('invalid 20ms PCM16')
                status=accept(r,data,len(data))
                if status<0:raise RuntimeError('Vosk decode error')
                if status==1:
                    new=decode(result(r),'text')
                    if new:committed.append(new)
                    count=1;text=' '.join(committed)
                else:
                    new=decode(partial(r),'partial')
                    text=' '.join(committed+([new] if new else []))
            elif action=='finish':
                if not r:raise RuntimeError('no session')
                new=decode(final(r),'text')
                if new:committed.append(new)
                text=' '.join(committed)
                rec_free(r);r=None
            else:raise ValueError('unknown action')
            emit({'text':text,'decode_count':count,'worker_wall_ms':(time.perf_counter()-t)*1000,'worker_cpu_ms':(time.process_time()-c)*1000})
        except Exception as e:
            emit({'error':type(e).__name__,'message':str(e)[:200]})
finally:
    if r:rec_free(r)
    model_free(m)
