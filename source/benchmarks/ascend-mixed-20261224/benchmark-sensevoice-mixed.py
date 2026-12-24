import base64, ctypes, hashlib, json, math, os, queue, statistics, subprocess, threading, time, unicodedata, wave
from pathlib import Path
from ctypes import wintypes
root=Path(os.environ.get('CNYU_OSE_OCTOP_ROOT', str(Path.home()/'.octop-demo')))
sample_dir=Path(__file__).resolve().parent
if os.name=='nt' and sample_dir.drive.casefold()!='d:':raise ValueError('OSE research output must resolve to D drive')
portable=root/'portable'
model=root/'speech-models'/'sensevoice-int8'
expected={'model.int8.onnx':'c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51',
          'tokens.txt':'f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc'}
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
assert all(sha(model/k)==v for k,v in expected.items())
manifest=json.loads((sample_dir/'samples.json').read_text(encoding='utf-8-sig'))
assert len(manifest)>=3 and len(set(x['row_idx'] for x in manifest))==len(manifest)
for row in manifest:
    p=sample_dir/row['file']; assert sha(p)==row['sha256']
    with wave.open(str(p)) as w:
        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,'NONE')
        row['duration_s']=w.getnframes()/16000
    row['payload']=json.dumps({'wavBase64':base64.b64encode(p.read_bytes()).decode('ascii')})
def normalized(s):
    return ''.join(c for c in unicodedata.normalize('NFKC',s).casefold() if not c.isspace() and not unicodedata.category(c).startswith(('P','Z')))
def edit(a,b):
    dp=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1): nxt.append(min(dp[j]+1,nxt[-1]+1,dp[j-1]+(x!=y)))
        dp=nxt
    return dp[-1]
class PMC(ctypes.Structure):
    _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(x,ctypes.c_size_t) for x in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage','PrivateUsage')]
mem=ctypes.WinDLL('psapi').GetProcessMemoryInfo
mem.argtypes=[wintypes.HANDLE,ctypes.POINTER(PMC),wintypes.DWORD];mem.restype=wintypes.BOOL
times=ctypes.WinDLL('kernel32',use_last_error=True).GetProcessTimes
times.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4
times.restype=wintypes.BOOL
def cpu_ms(p):
    f=[wintypes.FILETIME() for _ in range(4)]
    if not times(int(p._handle),*(ctypes.byref(q) for q in f)):raise ctypes.WinError(ctypes.get_last_error())
    return sum((q.dwHighDateTime<<32)|q.dwLowDateTime for q in f[2:])/10000
def memory(p):
    m=PMC();m.cb=ctypes.sizeof(PMC)
    if not mem(int(p._handle),ctypes.byref(m),m.cb): raise ctypes.WinError()
    return {k:getattr(m,k) for k in ['PeakWorkingSetSize','WorkingSetSize','PrivateUsage','PeakPagefileUsage']}
env=os.environ.copy()
env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(portable/'packages'),PYTHONUTF8='1',TEMP=str(sample_dir),TMP=str(sample_dir))
def read_queue(q,timeout=30):
    v=q.get(timeout=timeout)
    if not v: raise RuntimeError('worker exited')
    return json.loads(v)
results=[]
for run in range(3):
    begin=time.perf_counter()
    p=subprocess.Popen([str(portable/'runtime'/'python.exe'),'-B',str(portable/'sensevoice_worker.py'),str(model)],cwd=sample_dir,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',bufsize=1,creationflags=subprocess.CREATE_NO_WINDOW)
    q=queue.Queue()
    def reader(pipe=p.stdout):
        for line in pipe:q.put(line)
        q.put(None)
    threading.Thread(target=reader,daemon=True).start()
    try:
        ready=read_queue(q)
        assert ready.get('ready') is True,ready
        startup=(time.perf_counter()-begin)*1000
        for step,row in enumerate(manifest[run::3]):
            c0=cpu_ms(p);t=time.perf_counter()
            p.stdin.write(row['payload']+'\n');p.stdin.flush()
            answer=read_queue(q)
            dt=(time.perf_counter()-t)*1000
            assert isinstance(answer.get('text'),str),answer
            ref=normalized(row['text']);hyp=normalized(answer['text'])
            data={'run':run+1,'step':step+1,'phase':'first_request' if step==0 else 'warm','row_idx':row['row_idx'],'duration_s':row['duration_s'],'startup_ms':round(startup,3),'request_reply_ms':round(dt,3),'worker_cpu_ms':round(cpu_ms(p)-c0,3),'rtf':round(dt/1000/row['duration_s'],5),'reference':ref,'hypothesis':hyp,'raw_reference':row['text'],'raw_hypothesis':answer['text'],'edit_distance':edit(ref,hyp),'ref_characters':len(ref),'process_memory':memory(p)}
            results.append(data)
    finally:
        if p.stdin: p.stdin.close()
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
def summarize(records):
    ls=sorted(x['request_reply_ms'] for x in records)
    return {'n':len(ls),'p50_ms':statistics.median(ls),'max_ms':max(ls),'p95_nearest_rank_ms':ls[math.ceil(.95*len(ls))-1],'cer':sum(x['edit_distance'] for x in records)/sum(x['ref_characters'] for x in records)}
out={'scope':'installed Octop whole-WAV process only; no microphone, no application action, no real stream/endpoint or network isolation test','worker_sha256':sha(portable/'sensevoice_worker.py'),'model_hashes':expected,'samples':[{k:v for k,v in row.items() if k!='payload'} for row in manifest],'cold_starts_ms':[r['startup_ms'] for r in results if r['phase']=='first_request'],'first':summarize([r for r in results if r['phase']=='first_request']),'warm':summarize([r for r in results if r['phase']=='warm']),'peak_working_set_bytes':max(r['process_memory']['PeakWorkingSetSize'] for r in results),'peak_private_commit_bytes':max(r['process_memory']['PeakPagefileUsage'] for r in results),'results':results}
(sample_dir/'sensevoice-mixed-results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in out.items() if k not in ['results','samples']},ensure_ascii=False))
