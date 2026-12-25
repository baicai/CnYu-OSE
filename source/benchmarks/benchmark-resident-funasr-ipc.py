"""Research-only resident JSONL E2E on four predeclared existing public fixtures.
Usage: python -B benchmark-resident-funasr-ipc.py samples_root native_root out_json
No transcript/identity storage; deadline test retires worker before issuing new request.
"""
import base64, ctypes, hashlib, json, os, queue, re, statistics, subprocess, sys, threading, time
from ctypes import wintypes
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
WORKER=ROOT/'source'/'adapters'/'native_funasr_ipc.py'
K=ctypes.WinDLL('kernel32',use_last_error=True)
K.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];K.OpenProcess.restype=wintypes.HANDLE
K.GetProcessId.argtypes=[wintypes.HANDLE];K.GetProcessId.restype=wintypes.DWORD
K.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD];K.WaitForSingleObject.restype=wintypes.DWORD
K.TerminateProcess.argtypes=[wintypes.HANDLE,wintypes.UINT];K.TerminateProcess.restype=wintypes.BOOL
K.CloseHandle.argtypes=[wintypes.HANDLE];K.CloseHandle.restype=wintypes.BOOL
def require_d_research_path(path):
    p=Path(path).resolve()
    if os.name=='nt' and p.drive.casefold()!='d:':
        raise ValueError('OSE research path must resolve to D drive')
    return p
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fixture_payloads(root):
    items=[]
    for name in ('aishell-stratified-20261224','ascend-mixed-20261224'):
        d=root/name
        e=json.loads((ROOT/'doc'/'evidence'/(name+'-sample-hashes.json')).read_text(encoding='utf8'))
        m=d/'samples.json';assert sha(m)==e['source_manifest_sha256']
        manifest=json.loads(m.read_text(encoding='utf-8-sig'))
        lookup={x['public_row_index']:x['audio_sha256'] for x in e['samples']}
        assert {x['row_idx']:x['sha256'] for x in manifest}==lookup
        for a in manifest[:2]:
            p=d/a['file'];assert sha(p)==a['sha256']
            items.append({'cohort':name,'row':a['row_idx'],'sha256':a['sha256'],'wavBase64':base64.b64encode(p.read_bytes()).decode('ascii')})
    assert len(items)==4 and len({a['sha256'] for a in items})==4
    return items
class Session:
    def __init__(self,native,*,session_pcm=False):
        self.native=require_d_research_path(native);self.p=None;self.h=None;self.q=queue.Queue();self.pid=None;self.session_pcm=session_pcm
    def start(self):
        import ctypes as c
        class MS(c.Structure):
            _fields_=[('dwLength',wintypes.DWORD),('dwMemoryLoad',wintypes.DWORD)]+[(k,c.c_ulonglong) for k in ('ullTotalPhys','ullAvailPhys','ullTotalPageFile','ullAvailPageFile','ullTotalVirtual','ullAvailVirtual','ullAvailExtendedVirtual')]
        m=MS();m.dwLength=c.sizeof(m);assert K.GlobalMemoryStatusEx(c.byref(m)) and m.ullAvailPhys>=6*1024**3
        env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',PYTHONIOENCODING='utf-8',TEMP=str(self.native),TMP=str(self.native),NUMBA_CACHE_DIR=str(self.native/'numba'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
        env.pop('PYTHONPATH',None)
        t=time.perf_counter()
        self.p=subprocess.Popen([str(self.native/'venv'/'Scripts'/'python.exe'),'-B',str(WORKER),str(require_d_research_path(os.environ.get('CNYU_OSE_NATIVE_FUNASR_MODEL_DIR',str(self.native/'model'))))]+(['session-pcm'] if self.session_pcm else []),cwd=self.native,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf8',bufsize=1,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        def read():
            for s in self.p.stdout:self.q.put(s)
            self.q.put(None)
        threading.Thread(target=read,daemon=True).start()
        try:
            ready=self.read(45);ms=(time.perf_counter()-t)*1000
            assert ready['ready'] is True and (ready.get('sessionPCM') is True if self.session_pcm else ready.get('researchFixtures')==20)
            self.pid=ready['workerPid']
            assert type(self.pid) is int and self.pid>0
            self.h=K.OpenProcess(0x0001|0x00100000|0x1000,False,self.pid)
            assert self.h and K.GetProcessId(self.h)==self.pid
            return ms,ready['resources']
        except BaseException:
            self.close(force=True);raise
    def read(self,deadline):
        s=self.q.get(timeout=deadline)
        if s is None:raise RuntimeError('worker exited')
        assert len(s.encode('utf8'))<65536
        return json.loads(s)
    def request(self,value,deadline=90):
        payload=value if isinstance(value,str) else json.dumps(value,ensure_ascii=False)
        t=time.perf_counter()
        self.p.stdin.write(payload+'\n');self.p.stdin.flush()
        a=self.read(deadline)
        return a,(time.perf_counter()-t)*1000
    def close(self,force=False):
        if self.p is None:return False
        p=self.p;h=self.h;actual_dead=False
        try:
            if force and h and K.WaitForSingleObject(h,0)==258:
                assert K.TerminateProcess(h,1)
            try:p.stdin.close()
            except (BrokenPipeError,OSError):pass
            if h:
                result=K.WaitForSingleObject(h,5000)
                if result==258:
                    assert K.TerminateProcess(h,1);result=K.WaitForSingleObject(h,5000)
                actual_dead=result==0
                assert actual_dead,'inference process did not terminate'
            try:p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                # Retire only the owned still-running launcher tree, not a
                # named executable or unrelated process.
                subprocess.run(['taskkill.exe','/PID',str(p.pid),'/T','/F'],creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10,check=False)
                p.wait(timeout=5)
            return actual_dead or p.poll() is not None
        finally:
            if h:K.CloseHandle(h)
            self.h=None;self.p=None
def p95(a):
    import math
    a=sorted(a);return a[math.ceil(.95*len(a))-1]
def verify_unapproved_content():
    from importlib.util import spec_from_file_location,module_from_spec
    spec=spec_from_file_location('adapter',WORKER);module=module_from_spec(spec);spec.loader.exec_module(module)
    # Opaque repeated ASCII bytes, explicitly not audio or a WAV.
    payload=json.dumps({'wavBase64':base64.b64encode(b'non-audio unapproved fixture bytes'*3).decode(),'requestId':'unapproved'})
    try:module.parse_request(payload.encode(),module.fixture_hashes())
    except ValueError as e:assert str(e)=='fixture not approved for research'
    else:raise AssertionError('opaque input incorrectly admitted')
def main(samples,native,out):
    samples,native,out=map(require_d_research_path,(samples,native,out))
    verify_unapproved_content()
    items=fixture_payloads(samples)
    a=Session(native);b=None;results=[];faults=[]
    try:
        cold,ready_resources=a.start();pid=a.pid
        # One resident model, eight completed requests on four existing clips,
        # not an additional independent accuracy experiment.
        for i,x in enumerate(items*2):
            rid='warm-%02d'%i
            req={'wavBase64':x['wavBase64']}
            if i!=0:req['requestId']=rid  # legacy Octop request once, no ID
            response,ms=a.request(req)
            assert 'error' not in response and isinstance(response['text'],str) and response['text'].strip() and '\ufffd' not in response['text']
            assert ('requestId' not in response) if i==0 else response['requestId']==rid
            results.append({'row':x['row'],'cohort':x['cohort'],'phase':'first' if i==0 else 'warm','fixture_sha256':x['sha256'],'ipc_ms':ms,'cpu_ms':response['cpuMs'],**response['resources']})
        cases=[
            ('invalid-json','{'),
            ('invalid-base64',{'requestId':'bad64','wavBase64':'%%%'}),
            ('empty-audio-payload',{'requestId':'empty','wavBase64':''}),
            ('no-path-requests',{'requestId':'path','wavBase64':items[0]['wavBase64'],'path':'not-a-supported-field'}),
            ('invalid-id',{'requestId':'bad id','wavBase64':items[0]['wavBase64']}),
        ]
        for name,req in cases:
            response,ms=a.request(req)
            assert response['error']=='recognition-failed' and 'text' not in response
            assert set(response)<={'error','requestId'}
            if isinstance(req,dict) and re.fullmatch(r'[A-Za-z0-9_-]{1,64}',req['requestId']):
                assert response['requestId']==req['requestId']
            else:assert 'requestId' not in response
            faults.append({'case':name,'rejected':True,'ipc_ms':ms})
        response,recovery_ms=a.request({'requestId':'post-fault','wavBase64':items[-1]['wavBase64']})
        assert response['requestId']=='post-fault' and response['text']
        # Send a real valid public fixture with an intentionally tiny measured
        # caller deadline. Never replay it automatically; reset the whole worker.
        timed_out=False
        try:a.request({'requestId':'deadline','wavBase64':items[0]['wavBase64']},deadline=.001)
        except queue.Empty:timed_out=True
        assert timed_out,'deadline fixture unexpectedly completed in 1ms'
        assert a.close(force=True)
        a=None
        b=Session(native);restart,restart_resources=b.start();pid2=b.pid
        assert pid2!=pid
        response,after_restart_ms=b.request({'requestId':'new-after-reset','wavBase64':items[2]['wavBase64']})
        assert response['requestId']=='new-after-reset' and response['text'] and 'error' not in response
        assert b.close();b=None
        warm=[x['ipc_ms'] for x in results if x['phase']=='warm']
        result={'scope':'4 predeclared original public fixtures, 8 completed requests on one worker; no independent accuracy recount, no physical mic/key; invalid empty payload rejected, no silent waveform synthesized; timeout uses intentionally tiny test deadline, production caller timeout unchanged','unapproved_opaque_content_rejected_before_wav':True,'worker_script_sha256':sha(WORKER),'cold_ready_ms':cold,'initial_resources':ready_resources,'completed':results,'warm_p50_ms':statistics.median(warm),'warm_p95_ms':p95(warm),'warm_count':len(warm),'peak_ws_bytes':max(x['peakWorkingSetBytes'] for x in results),'peak_commit_bytes':max(x['peakCommitBytes'] for x in results),'errors':faults,'same_worker_post_errors_ms':recovery_ms,'timeout_test_deadline_ms':1,'timeout_retired_worker_confirmed':True,'different_worker_after_restart':True,'restart_ready_ms':restart,'restart_resources':restart_resources,'new_request_after_restart_ms':after_restart_ms,'all_workers_terminated':True}
        out.write_text(json.dumps(result,indent=2),encoding='utf8')
        print(json.dumps({k:v for k,v in result.items() if k!='completed'},ensure_ascii=False),flush=True)
    finally:
        if a:a.close()
        if b:b.close()
if __name__=='__main__':
    main(*(Path(x) for x in sys.argv[1:]))
