# Isolated local benchmark helper, not installed in Octop.
import base64,json,sys,time
from pathlib import Path
import numpy as np
import sherpa_onnx
m=Path(sys.argv[1])
observe_endpoint=len(sys.argv)==3 and sys.argv[2]=="observe-endpoint"
assert len(sys.argv)==2 or observe_endpoint
r=sherpa_onnx.OnlineRecognizer.from_transducer(
    tokens=str(m/'tokens.txt'),encoder=str(m/'encoder-epoch-99-avg-1.int8.onnx'),
    decoder=str(m/'decoder-epoch-99-avg-1.onnx'),joiner=str(m/'joiner-epoch-99-avg-1.int8.onnx'),
    num_threads=2,sample_rate=16000,feature_dim=80,provider='cpu',
    enable_endpoint_detection=observe_endpoint,decoding_method='greedy_search',debug=False)
def emit(o):print(json.dumps(o,ensure_ascii=True),flush=True)
def drain(s):
    count=0
    while r.is_ready(s):
        r.decode_stream(s); count+=1
        if count>500:raise RuntimeError('unbounded decoder')
    return count
emit({'ready':True,'runtime':sherpa_onnx.__version__})
s=None
for line in sys.stdin:
    try:
        t=time.perf_counter(); c=time.process_time()
        q=json.loads(line); action=q['action']; count=0
        if action=='start':
            s=r.create_stream()
        elif action=='chunk':
            if s is None:raise RuntimeError('no session')
            data=base64.b64decode(q['pcm'],validate=True)
            if len(data)>640 or len(data)%2:raise ValueError('max 20ms PCM16')
            s.accept_waveform(16000,np.frombuffer(data,dtype='<i2').astype(np.float32)/32768.0)
            count=drain(s)
        elif action=='finish':
            if s is None:raise RuntimeError('no session')
            s.input_finished();count=drain(s)
        else:raise ValueError('unknown action')
        text=r.get_result(s) if s is not None else ''
        endpoint=bool(r.is_endpoint(s)) if observe_endpoint and s is not None and action in ('chunk','finish') else False
        if action=='finish':s=None
        emit({'text':text,'endpoint':endpoint,'decode_count':count,'worker_wall_ms':(time.perf_counter()-t)*1000,'worker_cpu_ms':(time.process_time()-c)*1000})
    except Exception as e:
        emit({'error':type(e).__name__,'message':str(e)[:200]})
