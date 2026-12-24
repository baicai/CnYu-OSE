"""Verified X-ASR no-punct candidate on the original four public fixture hashes.
Uses only the original worker/20ms wall-clock SpeechSession with temporary
hardlinks to adapt filenames; no change to its decoding or product defaults.
"""
import ctypes,hashlib,json,os,threading,time,tempfile
from pathlib import Path
import verify_local_engine as h

ROOT=Path(__file__).resolve().parents[2]
MODEL=Path(r'D:\models\CnYu-OSE\x-asr-160ms-zh-en-int8-2026-06-05')
SAMPLES=Path(os.environ.get('CNYU_OSE_EXISTING_SAMPLES',r'D:\code\.webcodex-worktrees\tasks-candidate-resume-8d63f92c\Task\.local-test-tmp\asr-baseline-20261224'))
NATIVE=ROOT/'data'/'workspace'/'funasr-native-20261224'
OUT=ROOT/'data'/'workspace'/'x-asr-160ms-20261225'
SHA='bdf2c0f2474d34bf479871b0f298c74a6f6bf15f24a492dc5401aa3041811915'
ALIASES={'encoder.int8.onnx':'encoder-epoch-99-avg-1.int8.onnx',
         'decoder.onnx':'decoder-epoch-99-avg-1.onnx',
         'joiner.int8.onnx':'joiner-epoch-99-avg-1.int8.onnx',
         'tokens.txt':'tokens.txt'}
class PMC(ctypes.Structure):
    _fields_=[('cb',ctypes.c_ulong),('PageFaultCount',ctypes.c_ulong)]+[(k,ctypes.c_size_t) for k in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage','PrivateUsage')]

def resources(p):
    m=PMC();m.cb=ctypes.sizeof(m)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(int(p._handle)),ctypes.byref(m),m.cb):return {}
    return {'peak_ws_bytes':m.PeakWorkingSetSize,'peak_commit_bytes':m.PeakPagefileUsage}

def main():
    assert ROOT.drive.casefold()=='d:' and MODEL.drive.casefold()=='d:' and SAMPLES.drive.casefold()=='d:'
    manifest=json.loads((MODEL/'official-manifest.json').read_text('utf8'))
    assert manifest['archive_sha256']==SHA
    files={x['name']:x for x in manifest['files']}
    for n in files:
        p=MODEL/n
        assert p.stat().st_size==files[n]['size'] and h.sha(p)==files[n]['sha256']
    pre=[]
    for _ in range(3):pre.append(h.memory_floor(8));time.sleep(2)
    OUT.mkdir(exist_ok=True)
    result=OUT/'result.json';assert not result.exists()
    original_guard=h.memory_floor;handles=[];lock=threading.Lock();done=threading.Event();stopped=threading.Event();low=[min(pre)];mem=[];times={}
    old_stream=h.Stream
    def guard(floor):
        if stopped.is_set():raise RuntimeError('memory watchdog stopped this experiment')
        return original_guard(floor)
    def supervise():
        while not done.wait(.2):
            try:
                current=original_guard(0);low[0]=min(low[0],current)
                if current>=6.01:continue
            except Exception:pass
            stopped.set()
            with lock:
                for obj in handles:
                    p=getattr(obj,'p',None)
                    if p is not None and p.poll() is None:p.terminate()
            return
    with tempfile.TemporaryDirectory(prefix='alias-',dir=OUT) as tmp:
        alias=Path(tmp);original_manifest=[]
        for src,dst in ALIASES.items():
            a=alias/dst;os.link(MODEL/src,a)
            if dst=='tokens.txt':
                b=a.read_bytes();actual=hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()
            else:actual=h.sha(a)
            original_manifest.append({'name':dst,'size':a.stat().st_size,'etag':actual})
        (alias/'official-manifest.json').write_text(json.dumps(original_manifest),encoding='utf8')
        class CandidateStream(old_stream):
            def __init__(self,model,temp,observe_endpoint=False):
                guard(6)
                with lock:handles.append(self)
                super().__init__(alias,temp,observe_endpoint)
                guard(6)
            def close(self):
                p=getattr(self,'p',None)
                if p is not None and p.poll() is None:
                    r=resources(p)
                    if r:mem.append(r)
                super().close()
        class Speech(h.SpeechSession):
            def finish(self,publish=None):
                t=time.perf_counter();r=super().finish(publish)
                if self.request_id.startswith('public-'):times[self.request_id]=(time.perf_counter()-t)*1000
                return r
        h.Stream=CandidateStream;h.SpeechSession=Speech;h.memory_floor=guard
        t=threading.Thread(target=supervise,daemon=True);t.start()
        try:
            h.main(SAMPLES,NATIVE,result,mode='stream-endpoint')
            assert not stopped.is_set()
            x=json.loads(result.read_text('utf8'));assert len(x['completed'])==4
            for i,r in enumerate(x['completed']):r['finish_signal_to_final_ms']=times['public-%d'%i]
            x.update(artifact=manifest,preflight_available_gib=pre,min_monitored_available_gib=low[0],monitor_interval_ms=200,hard_stop_gib=6.01,model_worker_resources=mem,memory_guard_stopped=False,filename_adapter='hardlinks only; original decoder config and worker unchanged; no product or allowlist change')
            result.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
            print(json.dumps({'cold_ms':x['stream_cold_ms'],'min_gib':low[0],'rows':[{k:r[k] for k in ('seconds','units','stream_edits','first_partial_from_clip_start_ms','first_stable_against_stream_draft_ms','final_after_planned_end_ms','finish_signal_to_final_ms','partial_events','terminal_count')} for r in x['completed']],'resources':mem,'faults':x['faults']},ensure_ascii=True))
        finally:
            done.set();t.join(1)
            with lock:
                for obj in handles:
                    p=getattr(obj,'p',None)
                    if p is not None and p.poll() is None:p.terminate();p.wait(timeout=5)

if __name__=='__main__':main()
