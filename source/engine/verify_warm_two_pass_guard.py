"""Guard the existing real dual fixture harness; one prewarm and bounded short requests."""
import json,os,threading,time
from pathlib import Path
import verify_local_engine as h

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'data'/'workspace'/'warm-two-pass-20261225'
SAMPLES=Path(os.environ.get('CNYU_OSE_EXISTING_SAMPLES',r'D:\code\.webcodex-worktrees\tasks-candidate-resume-8d63f92c\Task\.local-test-tmp\asr-baseline-20261224')).resolve()
NATIVE=ROOT/'data'/'workspace'/'funasr-native-20261224'


def main():
    assert os.name=='nt' and OUT.drive.casefold()=='d:' and SAMPLES.drive.casefold()=='d:' and OUT.is_dir()
    original_guard=h.memory_floor
    pre=[]
    for _ in range(3):pre.append(original_guard(9));time.sleep(2)
    handles=[];lock=threading.Lock();done=threading.Event();stopped=threading.Event();low=[min(pre)];finish={}
    def keep(obj):
        with lock:handles.append(obj)
    def guard(floor):
        if stopped.is_set():raise RuntimeError('research memory watchdog stopped workers')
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
                    child=getattr(obj,'p',None)
                    if child is not None and child.poll() is None:
                        try:child.terminate()
                        except OSError:pass
            return
    class Stream(h.Stream):
        def __init__(self,*a,**kw):
            guard(9);keep(self)
            try:super().__init__(*a,**kw);guard(9)
            except BaseException:self.close();raise
    class Native(h.resident.Session):
        def __init__(self,*a,**kw):super().__init__(*a,**kw);keep(self)
        def start(self):guard(9);r=super().start();guard(9);return r
    class Speech(h.SpeechSession):
        def finish(self,publish=None):
            t=time.perf_counter();draft=[]
            def observed(e):
                if e.phase=='draft':draft.append((time.perf_counter()-t)*1000)
                if publish:publish(e)
            result=super().finish(observed if publish else None)
            if self.request_id.startswith('public-'):
                assert len(draft)==1 and len(result)==1 and result[0].committable
                finish[self.request_id]={'finish_signal_to_draft_ms':draft[0],'finish_signal_to_final_ms':(time.perf_counter()-t)*1000}
            return result
    h.memory_floor=guard;h.Stream=Stream;h.resident.Session=Native;h.SpeechSession=Speech
    t=threading.Thread(target=supervise,daemon=True);t.start();path=OUT/'warm-dual.json'
    try:
        assert not path.exists();h.main(SAMPLES,NATIVE,path,mode='dual');assert not stopped.is_set()
        evidence=json.loads(path.read_text('utf8'));assert len(evidence['completed'])==4 and len(finish)==4
        for i,row in enumerate(evidence['completed']):row.update(finish['public-%d'%i])
        evidence.update(preflight_available_gib=pre,min_monitored_available_gib=low[0],monitor_interval_ms=200,hard_stop_gib=6.01,both_resident_post_ready_floor_gib=9,memory_guard_stopped=False,latency_scope='actual finish signal measured in original SpeechSession; resident model prewarm excluded; no physical key')
        path.write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf8')
        print(json.dumps({'preflight':pre,'min_gib':low[0],'cold_ms':[evidence['stream_cold_ms'],evidence['refiner_cold_ms']],'rows':[{k:r.get(k) for k in ('units','stream_edits','refiner_edits','seconds','partial_events','first_stable_against_stream_draft_ms','finish_signal_to_draft_ms','finish_signal_to_final_ms','refine_ms','refiner_resources')} for r in evidence['completed']],'faults':evidence['faults']},ensure_ascii=True))
    finally:
        done.set();t.join(1)
        with lock:
            for obj in handles:
                child=getattr(obj,'p',None)
                if child is not None and child.poll() is None:child.terminate();child.wait(timeout=5)

if __name__=='__main__':main()
