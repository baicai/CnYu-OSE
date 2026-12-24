"""Measure original fixed samples with pinned Whisper tiny or Paraformer small via existing sherpa.
Usage: python -B benchmark-offline-whisper.py SOURCE_SAMPLE_ROOT MODEL_DIR OUTPUT_FILE [auto|zh|paraformer]
Never stores or prints transcripts; no microphone, synthesis or network.
"""
import base64, ctypes, hashlib, io, json, math, os, queue, re, statistics, subprocess, sys, threading, time, unicodedata, wave
from pathlib import Path
from ctypes import wintypes
def require_d_research_path(path):
    """Research writes and new model files in this Windows checkout stay on D."""
    p=Path(path).resolve()
    if os.name=='nt' and p.drive.casefold()!='d:':
        raise ValueError('OSE research path must resolve to D drive')
    return p
def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()
MODEL_HASHES = {'tiny-encoder.int8.onnx':'dd5531121627e7e184a6b8f6a6e353edf39b40e328032dfdc146b5a359a3e3d0','tiny-decoder.int8.onnx':'dd29c14f2104c14c3aca7dc8e13308190bbe4c65be21c82f4b86a27d8326b26b'}
PARAFORMER_HASHES={'model.int8.onnx':'3ef6c19369b912f7caf3cef8e545c5ccd1a33d9d7ec792a46668dc41c4b229ec'}
def verify_model(m,mode):
    if mode=='paraformer':
        assert all(sha(m/k)==v for k,v in PARAFORMER_HASHES.items())
        b=(m/'tokens.txt').read_bytes()
        assert len(b)==75352 and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()=='b93796992f79316b1e10dfa6f30a0a8c0962fe53'
        return
    assert all(sha(m / k)==v for k,v in MODEL_HASHES.items())
    b=(m/'tiny-tokens.txt').read_bytes()
    assert len(b)==816730 and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()=='a4edf0b719c10d28cd83f8c294449f99ff5d5dc0'
def worker(m,mode):
    import numpy as np, sherpa_onnx
    if mode=='paraformer':
        rec=sherpa_onnx.OfflineRecognizer.from_paraformer(paraformer=str(m/'model.int8.onnx'),tokens=str(m/'tokens.txt'),num_threads=2,sample_rate=16000,provider='cpu')
    else:
        rec=sherpa_onnx.OfflineRecognizer.from_whisper(encoder=str(m/'tiny-encoder.int8.onnx'), decoder=str(m/'tiny-decoder.int8.onnx'), tokens=str(m/'tiny-tokens.txt'), language='zh' if mode=='zh' else '', task='transcribe', num_threads=2, provider='cpu')
    print(json.dumps({'ready':True,'runtime':sherpa_onnx.__version__}),flush=True)
    for line in sys.stdin:
        with wave.open(io.BytesIO(base64.b64decode(json.loads(line)['wavBase64']))) as w:
            assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,'NONE')
            audio=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype('float32')/32768
        s=rec.create_stream()
        s.accept_waveform(16000,audio)
        rec.decode_stream(s)
        print(json.dumps({'text':s.result.text},ensure_ascii=False),flush=True)
def tokens(t,mixed):
    t=unicodedata.normalize('NFKC',t).casefold()
    if mixed:
        return re.findall(r"[\u3400-\u9fff]|[a-z]+(?:'[a-z]+)?|[0-9]+",t.replace('’',"'"))
    return [c for c in t if not c.isspace() and not unicodedata.category(c).startswith(('P','Z'))]
def distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):
            nxt.append(min(row[j]+1,nxt[-1]+1,row[j-1]+(x!=y)))
        row=nxt
    return row[-1]
class PMC(ctypes.Structure):
    _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(x,ctypes.c_size_t) for x in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage','PrivateUsage')]
mem=ctypes.WinDLL('psapi').GetProcessMemoryInfo
mem.argtypes=[wintypes.HANDLE,ctypes.POINTER(PMC),wintypes.DWORD];mem.restype=wintypes.BOOL
times=ctypes.WinDLL('kernel32',use_last_error=True).GetProcessTimes
times.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4;times.restype=wintypes.BOOL
def cpu(p):
    f=[wintypes.FILETIME() for _ in range(4)]
    assert times(int(p._handle),*(ctypes.byref(q) for q in f))
    return sum((q.dwHighDateTime<<32)|q.dwLowDateTime for q in f[2:])/10000
def memory(p):
    m=PMC();m.cb=ctypes.sizeof(PMC);assert mem(int(p._handle),ctypes.byref(m),m.cb)
    return {'peak_ws':m.PeakWorkingSetSize,'peak_commit':m.PeakPagefileUsage}
def pp(v):
    v=sorted(v)
    return {'p50':round(statistics.median(v),3),'p95':round(v[math.ceil(.95*len(v))-1],3)} if v else {}
def main(root,model,out,mode='auto'):
    root,model,out=map(require_d_research_path,(root,model,out))
    assert mode in ('auto','zh','paraformer')
    verify_model(model,mode)
    repo=Path(__file__).resolve().parents[2]
    portable=Path(os.environ.get('CNYU_OSE_OCTOP_ROOT',str(Path.home()/'.octop-demo')))/'portable'
    env=os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(portable/'packages'),PYTHONUTF8='1',TEMP=str(out.parent),TMP=str(out.parent))
    result={'model':'Paraformer small int8' if mode=='paraformer' else 'Whisper multilingual tiny int8', 'language':'bilingual model default' if mode=='paraformer' else mode, 'threads':2,'source_sha256':{k:sha(model/k) for k in ((*PARAFORMER_HASHES,'tokens.txt') if mode=='paraformer' else (*MODEL_HASHES,'tiny-tokens.txt'))},'mode':'whole WAV IPC; no true partial / hardware key event', 'cohorts':{}}
    for name,mixed,n,units in [('aishell-stratified-20261224',False,13,173),('ascend-mixed-20261224',True,7,107)]:
        if mode=='zh' and mixed:continue
        sample_dir=root/name
        evidence=json.loads((repo/'doc'/'evidence'/(name+'-sample-hashes.json')).read_text(encoding='utf-8'))
        manifest_path=sample_dir/'samples.json'
        assert sha(manifest_path)==evidence['source_manifest_sha256']
        manifest=json.loads(manifest_path.read_text(encoding='utf-8-sig'))
        assert len(manifest)==n
        expected={x['public_row_index']:x['audio_sha256'] for x in evidence['samples']}
        assert len(expected)==n and {x['row_idx']:x['sha256'] for x in manifest}==expected
        rows=[];ready=[];empty=[]
        for run in range(3):
            t=time.perf_counter()
            p=subprocess.Popen([str(portable/'runtime'/'python.exe'),'-B',str(Path(__file__).resolve()),'--worker',str(model),mode],cwd=out.parent,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',bufsize=1,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            q=queue.Queue()
            def reader(pipe=p.stdout):
                for line in pipe:q.put(line)
                q.put(None)
            threading.Thread(target=reader,daemon=True).start()
            def read():
                v=q.get(timeout=60);assert v is not None
                return json.loads(v)
            def request(payload):
                c=cpu(p);t=time.perf_counter()
                p.stdin.write(json.dumps({'wavBase64':base64.b64encode(payload).decode('ascii')})+'\n');p.stdin.flush()
                answer=read()
                return answer['text'],(time.perf_counter()-t)*1000,cpu(p)-c
            try:
                r=read();assert r['ready'] and r['runtime']=='2.0.1'
                ready.append(round((time.perf_counter()-t)*1000,3))
                for step,item in enumerate(manifest[run::3]):
                    f=sample_dir/item['file']
                    assert sha(f)==item['sha256']
                    with wave.open(str(f)) as w:
                        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,'NONE')
                        duration=w.getnframes()/16000
                    h,dt,c=request(f.read_bytes())
                    ref=tokens(item['text'],mixed);hyp=tokens(h,mixed)
                    a={'row':item['row_idx'],'bytes_sha256':item['sha256'],'phase':'first_request' if step==0 else 'warm','duration_s':duration,'edits':distance(ref,hyp),'ref_units':len(ref),'ipc_ms':round(dt,3),'rtf':round(dt/1000/duration,5),'cpu_ms':round(c,3),**memory(p)}
                    rows.append(a)
                # A zero-frame WAV only would be invalid for many reducers. Do not synthesize
                # a waveform or use private data; no empty-signal behavior claim.
            finally:
                if p.stdin:p.stdin.close()
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:p.kill();p.wait()
        assert len(rows)==n and sum(x['ref_units'] for x in rows)==units
        s={'rows':rows,'startup_ms':ready,'total_edits':sum(x['edits'] for x in rows),'units':units,'error_rate':sum(x['edits'] for x in rows)/units,'peak_ws':max(x['peak_ws'] for x in rows),'peak_commit':max(x['peak_commit'] for x in rows)}
        for group,subset in [('all',rows),('first',[x for x in rows if x['phase']=='first_request']),('warm',[x for x in rows if x['phase']=='warm'])]:
            s[group]={k:pp([x[k] for x in subset]) for k in ['ipc_ms','rtf','cpu_ms']}
        result['cohorts'][name]=s
        out.write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(name,json.dumps({k:v for k,v in s.items() if k!='rows'}),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='--worker':worker(Path(sys.argv[2]),sys.argv[3])
    else:main(*(Path(x) for x in sys.argv[1:4]), *(sys.argv[4:5]))
