"""Bounded Windows-only isolated two-worker stability test, not production."""
import base64, ctypes as c, datetime as dt, hashlib, json, os, queue, shutil, subprocess, threading, time, unicodedata, wave
from ctypes import wintypes as w
from pathlib import Path
here=Path(__file__).resolve().parent; base=here.parent
root=Path(os.environ.get('CNYU_OSE_OCTOP_ROOT', str(Path.home()/'.octop-demo'))); runtime=root/'portable'/'runtime'/'python.exe'; portable=root/'portable'; sense=root/'speech-models'/'sensevoice-int8'; zipmodel=Path(os.environ.get('CNYU_OSE_ZIPFORMER_MODEL_DIR',str(base/'zipformer-98590b7'))).resolve()
if os.name=='nt' and (here.resolve().drive.casefold()!='d:' or zipmodel.drive.casefold()!='d:'):raise ValueError('OSE soak research must resolve to D drive')
class Basic(c.Structure):
    _fields_=[('PerProcessUserTimeLimit',c.c_longlong),('PerJobUserTimeLimit',c.c_longlong),('LimitFlags',w.DWORD),('MinimumWorkingSetSize',c.c_size_t),('MaximumWorkingSetSize',c.c_size_t),('ActiveProcessLimit',w.DWORD),('Affinity',c.c_size_t),('PriorityClass',w.DWORD),('SchedulingClass',w.DWORD)]
class IO(c.Structure):
    _fields_=[(x,c.c_ulonglong) for x in ('ReadOperationCount','WriteOperationCount','OtherOperationCount','ReadTransferCount','WriteTransferCount','OtherTransferCount')]
class Extended(c.Structure):
    _fields_=[('BasicLimitInformation',Basic),('IoInfo',IO),('ProcessMemoryLimit',c.c_size_t),('JobMemoryLimit',c.c_size_t),('PeakProcessMemoryUsed',c.c_size_t),('PeakJobMemoryUsed',c.c_size_t)]
class Rate(c.Structure):
    _fields_=[('ControlFlags',w.DWORD),('CpuRate',w.DWORD)]
class Memory(c.Structure):
    _fields_=[('dwLength',w.DWORD),('dwMemoryLoad',w.DWORD)]+[(x,c.c_ulonglong) for x in ('ullTotalPhys','ullAvailPhys','ullTotalPageFile','ullAvailPageFile','ullTotalVirtual','ullAvailVirtual','ullAvailExtendedVirtual')]
class PMC(c.Structure):
    _fields_=[('cb',w.DWORD),('PageFaultCount',w.DWORD)]+[(x,c.c_size_t) for x in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaPeakNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage','PrivateUsage')]
k=c.WinDLL('kernel32',use_last_error=True); ps=c.WinDLL('psapi',use_last_error=True)
k.CreateJobObjectW.argtypes=[c.c_void_p,w.LPCWSTR];k.CreateJobObjectW.restype=w.HANDLE
k.SetInformationJobObject.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD]; k.SetInformationJobObject.restype=w.BOOL
k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE];k.AssignProcessToJobObject.restype=w.BOOL
k.CloseHandle.argtypes=[w.HANDLE]; k.CloseHandle.restype=w.BOOL
k.GlobalMemoryStatusEx.argtypes=[c.POINTER(Memory)]; k.GlobalMemoryStatusEx.restype=w.BOOL
ps.GetProcessMemoryInfo.argtypes=[w.HANDLE,c.POINTER(PMC),w.DWORD];ps.GetProcessMemoryInfo.restype=w.BOOL
def check(v):
    if not v: raise OSError(c.get_last_error(),'Windows admission/resource API')
    return v
def free():
    m=Memory(); m.dwLength=c.sizeof(m);check(k.GlobalMemoryStatusEx(c.byref(m)));return m.ullAvailPhys
def memory(p):
    m=PMC(); m.cb=c.sizeof(m);check(ps.GetProcessMemoryInfo(int(p._handle),c.byref(m),m.cb));return {'rss':m.WorkingSetSize,'peak_rss':m.PeakWorkingSetSize,'private':m.PrivateUsage}
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def utc():return dt.datetime.now(dt.timezone.utc).isoformat()
def atomic(path, obj):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,indent=2),encoding='utf-8');os.replace(tmp,path)
def norm(s):return ''.join(x for x in unicodedata.normalize('NFKC',s).casefold() if not x.isspace() and not unicodedata.category(x).startswith(('P','Z')))
def edit(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):nxt.append(min(row[j]+1,nxt[j-1]+1,row[j-1]+(x!=y)))
        row=nxt
    return row[-1]
class End(Exception):pass
start=time.time();deadline=start+86400;period=900; job=None; workers={}; count=0; terminal='initializing'; last_error=None
state={'pid':os.getpid(),'start_utc':utc(),'deadline_utc':dt.datetime.fromtimestamp(deadline,dt.timezone.utc).isoformat(),'interval_seconds':period,'scope':'One prior public fixed utterance per engine each 15min, no mic/network/model change, wall time not continuous uptime','status':'initializing','workers':{},'cycles':0,'cpu_job_cap_percent':15,'job_commit_limit_bytes':3*1024**3,'process_commit_limit_bytes':2*1024**3,'available_ram_stop_bytes':6*1024**3,'disk_stop_bytes':2*1024**3}
def update(status):
    state.update(status=status,last_utc=utc(),cycles=count,avail_ram=free(),free_disk=shutil.disk_usage(here).free)
    atomic(here/'progress.json',state)
def guard():
    if (here/'stop.request').exists():raise End('manual_stop')
    if time.time()>=deadline:raise End('24h_wall_deadline')
    if free()<6*1024**3 or shutil.disk_usage(here).free<2*1024**3:raise End('resource_floor')
    for _,(p,q) in workers.items():
        if p.poll() is not None:raise End('worker_exited')
def listen(pipe,q):
    for line in pipe:q.put(line)
    q.put(None)
def read(q,timeout=20):
    until=time.monotonic()+timeout
    while True:
        guard()
        try:
            raw=q.get(timeout=max(.01,min(1,until-time.monotonic())))
            if not raw:raise End('worker_pipe_closed')
            obj=json.loads(raw)
            if 'error' in obj:raise End('worker_error')
            return obj
        except queue.Empty:
            if time.monotonic()>=until:raise End('worker_timeout')
def req(name,obj):
    p,q=workers[name];t=time.perf_counter();p.stdin.write(json.dumps(obj)+'\n');p.stdin.flush();a=read(q)
    return a,(time.perf_counter()-t)*1000
def spawn(name,script,model):
    env=os.environ.copy();env.update(PYTHONPATH=str(portable/'packages'),PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',TEMP=str(here),TMP=str(here),OMP_NUM_THREADS='2',MKL_NUM_THREADS='2')
    t=time.perf_counter();p=subprocess.Popen([str(runtime),'-B',str(script),str(model)],cwd=here,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',bufsize=1,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    try:check(k.AssignProcessToJobObject(job,int(p._handle)))
    except Exception:p.kill();p.wait();raise
    q=queue.Queue();workers[name]=(p,q);threading.Thread(target=listen,args=(p.stdout,q),daemon=True).start()
    if read(q,45).get('ready') is not True:raise End('worker_not_ready')
    state['workers'][name]={'pid':p.pid,'cold_start_ms':round((time.perf_counter()-t)*1000,3),'initial_memory':memory(p),'worker_sha256':sha(script)}
try:
    with (here/'started.lock').open('x') as f:f.write(str(os.getpid()))
    update('initializing');guard()
    sample_manifest=json.loads((base/'samples.json').read_text(encoding='utf-8-sig')); sample=sample_manifest[0]; wav=base/sample['file']
    assert sha(wav)==sample['sha256']
    for fn,expected in {'model.int8.onnx':'c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51','tokens.txt':'f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc'}.items():assert sha(sense/fn)==expected
    zmanifest=json.loads((zipmodel/'official-manifest.json').read_text(encoding='utf-8-sig'))
    for obj in zmanifest:
        p=zipmodel/obj['name']; assert p.stat().st_size==obj['size']
        digest=hashlib.sha1(('blob '+str(p.stat().st_size)+'\0').encode()+p.read_bytes()).hexdigest() if p.name=='tokens.txt' else sha(p)
        assert digest==obj['etag']
    with wave.open(str(wav)) as f:
        assert (f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getcomptype())==(1,2,16000,'NONE');pcm=f.readframes(f.getnframes())
    assert 0.1<len(pcm)/32000<12
    ref=norm(sample['text']); state['sample']={'sha256':sample['sha256'],'duration_s':len(pcm)/32000,'reference_units':len(ref)}
    job=check(k.CreateJobObjectW(None,None)); limits=Extended();limits.BasicLimitInformation.LimitFlags=0x2000|0x200|0x400;limits.ProcessMemoryLimit=2*1024**3;limits.JobMemoryLimit=3*1024**3
    check(k.SetInformationJobObject(job,9,c.byref(limits),c.sizeof(limits)))
    rate=Rate(1|4,1500); check(k.SetInformationJobObject(job,15,c.byref(rate),c.sizeof(rate)))
    spawn('SenseVoice',portable/'sensevoice_worker.py',sense);spawn('Zipformer',base/'zipformer-stream-worker.py',zipmodel)
    update('running')
    next_at=time.time();last_at=None
    while True:
        guard(); now=time.time()
        if now<next_at:
            time.sleep(min(30,next_at-now,deadline-now));update('sleeping');continue
        row={'cycle':count+1,'utc':utc(),'gap_seconds':None if last_at is None else round(now-last_at,3),'missed_intervals':max(0,int((now-next_at)//period)),'results':{}}
        last_at=now;next_at=now+period
        a,ms=req('SenseVoice',{'wavBase64':base64.b64encode(wav.read_bytes()).decode('ascii')})
        hypo=norm(a['text']);row['results']['SenseVoice']={'reply_ms':round(ms,3),'edits':edit(ref,hypo),'units':len(ref),'nonempty':bool(hypo),'memory':memory(workers['SenseVoice'][0])}
        a,_=req('Zipformer',{'action':'start'});assert not a['text']
        began=time.perf_counter();partials=[];lag=0
        for i in range(0,len(pcm),640):
            guard();chunk=pcm[i:i+640]; target=began+(i+len(chunk))/32000;time.sleep(max(0,target-time.perf_counter()));lag=max(lag,(time.perf_counter()-target)*1000)
            a,_=req('Zipformer',{'action':'chunk','pcm':base64.b64encode(chunk).decode('ascii')});partials.append(((time.perf_counter()-began)*1000,norm(a['text'])))
        a,ms=req('Zipformer',{'action':'finish'});final=norm(a['text'])
        stable=next((t for i,(t,s) in enumerate(partials) if s and final.startswith(s) and all(z.startswith(s) for _,z in partials[i:])),None)
        row['results']['Zipformer']={'finish_ms':round(ms,3),'first_stable_ms':None if stable is None else round(stable,3),'from_planned_end_ms':round((time.perf_counter()-began-len(pcm)/32000)*1000,3),'max_chunk_lag_ms':round(lag,3),'edits':edit(ref,final),'units':len(ref),'nonempty':bool(final),'memory':memory(workers['Zipformer'][0])}
        with (here/'cycles.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row)+'\n');f.flush();os.fsync(f.fileno())
        count+=1;state['last_cycle']=row;update('sleeping')
except End as e:terminal=str(e)
except Exception as e: terminal='error';last_error=type(e).__name__
finally:
    for p,q in workers.values():
        try:p.stdin.close()
        except Exception:pass
    if job:k.CloseHandle(job)
    for p,q in workers.values():
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.wait(timeout=5)
    state.update(stopped_utc=utc(),terminal_reason=terminal,error_category=last_error,child_exit={name:p.poll() for name,(p,q) in workers.items()})
    update('stopped')
