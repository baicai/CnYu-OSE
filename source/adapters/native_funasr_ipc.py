"""OSE local native FunASR worker; frozen fixtures by default, explicit session PCM optional.
Compatible fields with Octop offline IPC. Not packaged into Octop.
"""
import base64, ctypes, hashlib, io, json, os, re, sys, time, wave
from ctypes import wintypes
from pathlib import Path

MAX_LINE = 4_500_000
MAX_WAV = 16000 * 2 * 45 + 44
HASHES = {
    'model_quant.onnx':'246cf7551f0cd8f1a320a02ea5f145c8df2c433703f55cd6a67f4006cfe87c9f',
    'config.yaml':'ad17decfc358cbf3f65ee6a18e44258cc8ff81662bcffc6da4cd11a5e3a3a2de',
    'am.mvn':'29b3c740a2c0cfc6b308126d31d7f265fa2be74f3bb095cd2f143ea970896ae5',
    'tokens.json':'af1ac50dae95f5c10101c5aa089bf19ceaf046f0873fe1354e9fc2cd574a9763',
}
ROOT = Path(__file__).resolve().parents[2]
ID = re.compile(r'[A-Za-z0-9_-]{1,64}\Z')

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def fixture_hashes():
    allowed = set()
    for n in ('aishell-stratified-20261224','ascend-mixed-20261224'):
        rows=json.loads((ROOT/'doc'/'evidence'/(n+'-sample-hashes.json')).read_text(encoding='utf8'))['samples']
        allowed.update(x['audio_sha256'] for x in rows)
    assert len(allowed)==20
    return allowed

def no_network(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.sendto','subprocess.Popen'):
        raise RuntimeError('research-local-only')

def receive_line():
    b=sys.stdin.buffer.readline(MAX_LINE+1)
    if not b:
        return None
    if len(b)>MAX_LINE or not b.endswith(b'\n'):
        # Drain a malformed long line in bounded pieces; no unbounded read.
        while b and not b.endswith(b'\n'):
            b=sys.stdin.buffer.readline(MAX_LINE+1)
        return b''
    return b

def emit(response):
    sys.stdout.write(json.dumps(response,ensure_ascii=False,separators=(',',':'))+'\n')
    sys.stdout.flush()

def parse_request(line,allowed):
    request=json.loads(line.decode('utf-8','strict'))
    if type(request) is not dict or set(request)-{'wavBase64','requestId'}:
        raise ValueError('invalid request')
    rid=request.get('requestId')
    if 'requestId' in request and (type(rid) is not str or not ID.fullmatch(rid)):
        raise ValueError('invalid request ID')
    encoded=request.get('wavBase64')
    if type(encoded) is not str or len(encoded)>MAX_LINE:
        raise ValueError('invalid audio')
    data=base64.b64decode(encoded,validate=True)
    if not 46<=len(data)<=MAX_WAV:
        raise ValueError('invalid audio size')
    if hashlib.sha256(data).hexdigest() not in allowed:
        raise ValueError('fixture not approved for research')
    with wave.open(io.BytesIO(data),'rb') as wav:
        if (wav.getnchannels(),wav.getsampwidth(),wav.getframerate(),wav.getcomptype())!=(1,2,16000,'NONE'):
            raise ValueError('invalid WAV')
        frames=wav.readframes(wav.getnframes())
        if len(frames)<3200 or len(frames)!=2*wav.getnframes():
            raise ValueError('invalid frames')
    return rid,frames

class PMC(ctypes.Structure):
    _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(k,ctypes.c_size_t) for k in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage','PrivateUsage')]

def resources():
    ctypes.windll.kernel32.GetCurrentProcess.restype=wintypes.HANDLE
    mem=ctypes.windll.psapi.GetProcessMemoryInfo
    mem.argtypes=[wintypes.HANDLE,ctypes.POINTER(PMC),wintypes.DWORD];mem.restype=wintypes.BOOL
    m=PMC();m.cb=ctypes.sizeof(m)
    assert mem(ctypes.windll.kernel32.GetCurrentProcess(),ctypes.byref(m),m.cb)
    return {'peakWorkingSetBytes':m.PeakWorkingSetSize,'peakCommitBytes':m.PeakPagefileUsage}

def parse_session_pcm(line):
    """Exact bounded direct PCM contract, never a path or arbitrary WAV."""
    request=json.loads(line.decode("utf-8","strict"))
    if type(request) is not dict or set(request)!={"requestId","pcmBase64"}:
        raise ValueError("invalid request")
    rid=request["requestId"];encoded=request["pcmBase64"]
    if type(rid) is not str or not ID.fullmatch(rid) or type(encoded) is not str:
        raise ValueError("invalid request")
    frames=base64.b64decode(encoded,validate=True)
    if not 3200<=len(frames)<=16000*2*45 or len(frames)%2:
        raise ValueError("invalid PCM size")
    return rid,frames

def main(model,session_pcm=False):
    sys.addaudithook(no_network)
    import importlib.metadata as md
    import numpy as np
    from funasr_onnx import Paraformer
    assert md.version('funasr-onnx')=='0.4.13' and md.version('onnxruntime')=='1.32.0'
    assert all(digest(model/k)==v for k,v in HASHES.items())
    allowed=None if session_pcm else fixture_hashes()
    # Exact local model/config guard prevents auto-download/export fallback.
    rec=Paraformer(str(model),batch_size=1,device_id=-1,quantize=True,intra_op_num_threads=2)
    emit({'ready':True,'workerPid':os.getpid(),'sessionPCM':True,'resources':resources()} if session_pcm else {'ready':True,'workerPid':os.getpid(),'researchFixtures':len(allowed),'resources':resources()})
    for line in iter(receive_line,None):
        rid=None
        try:
            # A valid ID can be returned for malformed audio, but never echo
            # an arbitrary field/value or user-supplied path in error output.
            preview=json.loads(line.decode('utf-8','strict'))
            if type(preview) is dict:
                candidate=preview.get('requestId')
                if type(candidate) is str and ID.fullmatch(candidate):
                    rid=candidate
            rid,frames=parse_session_pcm(line) if session_pcm else parse_request(line,allowed)
            start=time.process_time()
            a=np.frombuffer(frames,dtype='<i2').astype('float32')/32768
            rows=rec(a)
            if len(rows)!=1 or 'preds' not in rows[0]:
                raise ValueError('invalid response')
            pred=rows[0]['preds']
            text=pred[0] if isinstance(pred,tuple) else pred
            if not isinstance(text,str) or '\ufffd' in text:
                raise ValueError('invalid Unicode')
            out={'text':text.strip(),'cpuMs':(time.process_time()-start)*1000,'resources':resources()}
            if rid is not None:
                out['requestId']=rid
            # Keep the original Go consumer's 64KiB scanner bound.
            if len(json.dumps(out,ensure_ascii=False).encode('utf8'))>=64000:
                raise ValueError('excess response')
            emit(out)
        except Exception:
            response={'error':'recognition-failed'}
            if rid is not None:
                response['requestId']=rid
            emit(response)

if __name__=='__main__':
    try:
        if len(sys.argv) not in (2,3) or (len(sys.argv)==3 and sys.argv[2]!='session-pcm'):
            raise ValueError('expected exact local model directory')
        main(Path(sys.argv[1]).resolve(),session_pcm=len(sys.argv)==3)
    except Exception:
        # Generic fatal status; traceback/paths/transcripts never logged.
        sys.stderr.write('worker-start-failed\n')
        sys.exit(1)
