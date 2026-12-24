import base64,ctypes,hashlib,json,math,os,queue,statistics,subprocess,threading,time,unicodedata,wave
from pathlib import Path
from ctypes import wintypes
root=Path(os.environ.get('CNYU_OSE_OCTOP_ROOT', str(Path.home()/'.octop-demo')))/'portable'
d=Path(__file__).resolve().parent
model=Path(os.environ.get('CNYU_OSE_ZIPFORMER_MODEL_DIR',str(d.parent/'zipformer-98590b7'))).resolve()
if os.name=='nt' and (model.drive.casefold()!='d:' or d.resolve().drive.casefold()!='d:'):raise ValueError('OSE research path must resolve to D drive')
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def git_blob(p):
    b=p.read_bytes();return hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()
manifest=json.loads((model/'official-manifest.json').read_text(encoding='utf-8-sig'))
assert len(manifest)==4
for x in manifest:
    p=model/x['name'];assert p.stat().st_size==x['size'];assert (git_blob(p) if p.name=='tokens.txt' else sha(p))==x['etag']
rows=json.loads((d/'samples.json').read_text(encoding='utf-8-sig'))
assert len(rows)>=3 and len(set(x['row_idx'] for x in rows))==len(rows)
for x in rows:
    p=d/x['file'];assert sha(p)==x['sha256']
    with wave.open(str(p)) as w:
        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,'NONE')
        x['duration_s']=w.getnframes()/16000;x['pcm']=w.readframes(w.getnframes())
def normalized(s):return ''.join(c for c in unicodedata.normalize('NFKC',s).casefold() if not c.isspace() and not unicodedata.category(c).startswith(('P','Z')))
def edit(a,b):
    dp=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):nxt.append(min(dp[j]+1,nxt[-1]+1,dp[j-1]+(x!=y)))
        dp=nxt
    return dp[-1]
class PMC(ctypes.Structure):
    _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(x,ctypes.c_size_t) for x in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage','PrivateUsage')]
mem=ctypes.WinDLL('psapi').GetProcessMemoryInfo;mem.argtypes=[wintypes.HANDLE,ctypes.POINTER(PMC),wintypes.DWORD];mem.restype=wintypes.BOOL
def memory(p):
    m=PMC();m.cb=ctypes.sizeof(PMC)
    if not mem(int(p._handle),ctypes.byref(m),m.cb):raise ctypes.WinError()
    return {k:getattr(m,k) for k in ['PeakWorkingSetSize','WorkingSetSize','PrivateUsage','PeakPagefileUsage']}
env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(root/'packages'),PYTHONUTF8='1',TEMP=str(d),TMP=str(d))
results=[]; empties=[]; cold=[]
for run in range(3):
    t=time.perf_counter()
    p=subprocess.Popen([str(root/'runtime'/'python.exe'),'-B',str(d.parent/'zipformer-stream-worker.py'),str(model)],cwd=d,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',bufsize=1,creationflags=subprocess.CREATE_NO_WINDOW)
    q=queue.Queue()
    def reader(pipe=p.stdout):
        for line in pipe:q.put(line)
        q.put(None)
    threading.Thread(target=reader,daemon=True).start()
    def read():
        v=q.get(timeout=30)
        if not v:raise RuntimeError('worker exited')
        a=json.loads(v)
        if 'error' in a:raise RuntimeError(str(a))
        return a
    def req(o):
        t0=time.perf_counter();p.stdin.write(json.dumps(o)+'\n');p.stdin.flush();a=read()
        return a,(time.perf_counter()-t0)*1000
    try:
        ok=read();assert ok.get('ready') is True,ok
        cold.append(round((time.perf_counter()-t)*1000,3))
        for step,x in enumerate(rows[run::3]):
            a,start_ms=req({'action':'start'})
            assert not a['text'],'new session retained text'
            begin=time.perf_counter(); partials=[];latencies=[]; cpu=0.;worker_ms=0.;late=[]
            for idx in range(0,len(x['pcm']),640):
                chunk=x['pcm'][idx:idx+640]
                target=begin+(idx+len(chunk))/32000
                time.sleep(max(0,target-time.perf_counter()))
                late.append(max(0,(time.perf_counter()-target)*1000))
                a,rt=req({'action':'chunk','pcm':base64.b64encode(chunk).decode('ascii')})
                latencies.append(rt);cpu+=a['worker_cpu_ms'];worker_ms+=a['worker_wall_ms']
                partials.append(((time.perf_counter()-begin)*1000,normalized(a['text'])))
            target_end=begin+x['duration_s']
            a,f_ms=req({'action':'finish'})
            total_from_planned_end=(time.perf_counter()-target_end)*1000
            final=normalized(a['text']);cpu+=a['worker_cpu_ms'];worker_ms+=a['worker_wall_ms']
            observed=next((t for t,s in partials if s),None)
            stable=next((t for i,(t,s) in enumerate(partials) if s and final.startswith(s) and all(z.startswith(s) for _,z in partials[i:])),None)
            ref=normalized(x['text'])
            results.append({'run':run+1,'step':step+1,'phase':'first' if step==0 else 'warm','row_idx':x['row_idx'],'duration_s':x['duration_s'],'start_session_ms':round(start_ms,3),'first_nonempty_from_clip_start_ms':observed,'first_stable_from_clip_start_ms':stable,'finish_call_ms':f_ms,'from_planned_clip_end_to_final_ms':total_from_planned_end,'max_chunk_schedule_lag_ms':max(late),'ipc_rtf_excluding_real_time_sleep':(sum(latencies)+f_ms+start_ms)/1000/x['duration_s'],'worker_processing_rtf':worker_ms/1000/x['duration_s'],'worker_cpu_ms':cpu,'reference':ref,'hypothesis':final,'raw_reference':x['text'],'raw_hypothesis':a['text'],'edit_distance':edit(ref,final),'ref_characters':len(ref),'process_memory':memory(p),'partial_transitions':[(round(t,3),v) for j,(t,v) in enumerate(partials) if j==0 or v!=partials[j-1][1]]})
            print('run',run+1,'step',step+1,'CER edits',results[-1]['edit_distance'],'final ms',round(f_ms,1),flush=True)
        a,_=req({'action':'start'});assert not a['text']
        try:
            a,ms=req({'action':'finish'});empties.append({'run':run+1,'text':a['text'],'finish_call_ms':ms})
        except Exception as e:
            empties.append({'run':run+1,'error':str(e)[:200]})
    finally:
        if p.stdin:p.stdin.close()
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
def metric(records,key):
    vals=[x[key] for x in records if x[key] is not None]
    if not vals:return {'n':0,'missing':len(records)}
    vals.sort();return {'n':len(vals),'missing':len(records)-len(vals),'p50':statistics.median(vals),'p95_nearest_rank':vals[math.ceil(.95*len(vals))-1],'max':max(vals)}
keys=['first_nonempty_from_clip_start_ms','first_stable_from_clip_start_ms','finish_call_ms','from_planned_clip_end_to_final_ms','max_chunk_schedule_lag_ms','ipc_rtf_excluding_real_time_sleep','worker_processing_rtf','worker_cpu_ms']
summary={phase:{k:metric([r for r in results if phase=='all' or r['phase']==phase],k) for k in keys} for phase in ['all','first','warm']}
out={'scope':'20ms paced PCM16 IPC through local worker; no physical microphone/key/endpoint or OS network isolation; timestamps from clip start not silence-trimmed speech onset. No audio generation. Explicit finish input_finished and drain; no padding.','runtime':'sherpa_onnx 2.0.1','threads':2,'manifest':manifest,'worker_sha256':sha(d.parent/'zipformer-stream-worker.py'),'samples':[{k:v for k,v in x.items() if k!='pcm'} for x in rows],'cold_starts_ms':cold,'summary':summary,'cer':sum(x['edit_distance'] for x in results)/sum(x['ref_characters'] for x in results),'errors':sum(x['edit_distance'] for x in results),'ref_chars':sum(x['ref_characters'] for x in results),'empty_segments':empties,'peak_working_set_bytes':max(x['process_memory']['PeakWorkingSetSize'] for x in results),'peak_commit_bytes':max(x['process_memory']['PeakPagefileUsage'] for x in results),'results':results}
(d/'zipformer-mixed-results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in out.items() if k not in ['manifest','samples','results','scope']},ensure_ascii=False))
