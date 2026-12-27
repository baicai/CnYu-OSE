"""Actual old/new Windows Tk F8 intent and pinned ASR using only public PCM.
The baseline is fixed Git source 956b6bb; no physical input or clipboard calls.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import tkinter as tk

from runtime_memory import read_windows_memory

ROOT=Path(__file__).resolve().parents[2]
BASE='956b6bb099ee03f8086016a670aa207a2b8e475c'
BASELINES={
    'input_controller': 'b5df51803b48d07bfce96b8cf3b1b7daea68aa10f0928bf22ce95df83a133e20',
    'input_window': 'cedbafb6d296f62e995ec74161d4839fa9b176441465d8afddb46381c744ad4e',
}


def memory(floor):
    m=read_windows_memory()
    if min(m.physical_gib,m.commit_gib)<floor:raise RuntimeError('research memory floor')
    return [m.physical_gib,m.commit_gib]


def arm(stage,mode):
    assert mode in ('baseline','candidate')
    if mode=='baseline':
        for name,digest in BASELINES.items():
            p=stage/(name+'.baseline.py')
            assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
            spec=importlib.util.spec_from_file_location(name,p)
            m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m)
        # The baseline file is loaded from a test-only D stage; keep its real
        # original model/root location rather than deriving from staged source.
        sys.modules['input_window'].ROOT=ROOT
    from input_window import Window,Replay,SAMPLES
    from microphone_window import controller
    from verify_natural_endpoint import verified_inputs,verify_model
    import verify_local_engine as h
    assert ROOT.drive.lower()=='d:'
    start_memory=memory(9);verify_model(SAMPLES)
    _,items=verified_inputs(SAMPLES,include_all=True)
    row,pcm,_,ref=next(x for x in items if x[0]['cohort']=='aishell' and x[0]['index']==2)
    sent=threading.Event();entered=threading.Event();calls=[];ready_workers=[];captures=[];copied=[]
    def source(rid,cb,cancel,stop):
        captures.append((rid,time.perf_counter()))
        Replay(pcm)(rid,cb,cancel);sent.set()
        while not (cancel.is_set() or stop.is_set()):cancel.wait(.01)
    c=controller(None,None,source=source,product_mode=True)
    factory=c.factory
    def observe_factory(rid,cancel):
        calls.append(rid);entered.set()
        session,cleanup=factory(rid,cancel)
        ready_workers.append((rid,session.stream.p.pid))
        return session,cleanup
    c.factory=observe_factory
    root=tk.Tk();root.withdraw();w=Window(root,c,live=True,copy_sink=copied.append)
    low=list(start_memory)
    def wait(pred,seconds=60):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            if pred():return
            root.update()
            m=memory(6.01)
            low[:]=[min(a,b) for a,b in zip(low,m)]
            time.sleep(.015)
        raise RuntimeError('bounded local test wait')
    result={}
    try:
        root.after_idle(c.prepare);wait(entered.is_set)
        assert c.snapshot().state=='preparing'
        initial_rid=c.snapshot().request_id
        initial_worker=c.job['worker']
        w.press_to_record();assert c.snapshot().state=='starting'
        w.release_to_finish()
        if mode=='baseline':
            assert c.snapshot().state=='cancelling'
            wait(lambda:not initial_worker.is_alive())
            assert c.snapshot().state=='cancelled'
        else:
            assert c.snapshot().state in ('preparing','prepared')
            wait(lambda:c.snapshot().state in ('prepared','error'))
            assert c.snapshot().state=='prepared' and c.job['worker'] is initial_worker
            assert c.snapshot().request_id==initial_rid and len(ready_workers)==1
        assert captures==[] and c.snapshot().finals==0 and copied==[]
        wait(lambda:str(w.start.cget('state'))=='normal')
        start=time.perf_counter()
        w.press_to_record();wait(lambda:sent.is_set() or c.snapshot().state=='error')
        assert sent.is_set() and len(captures)==1 and c.job['bytes']==len(pcm)
        if mode=='baseline':assert len(calls)==2 and captures[0][0]!=initial_rid
        else:assert len(calls)==1 and captures[0][0]==initial_rid and c.job['worker'] is initial_worker
        w.release_to_finish();wait(lambda:not c.job['worker'].is_alive(),30)
        v=c.snapshot();assert (v.state,v.finals)==('final',1) and v.final_source=='stream'
        wait(lambda:str(w.copy.cget('state'))=='normal')
        assert copied==[] and w.text.get('1.0','end-1c')==v.text
        assert c.warm_runtime.warm and ready_workers[-1][1]==c.warm_runtime.slot[0][0].p.pid
        result={'mode':mode,'fixture_sha256':row['audio_sha256'],'first_early_release_capture_count':0,'first_early_release_final_count':0,'second_click_to_source_ms':(captures[0][1]-start)*1000,'factory_invocations':len(calls),'same_initial_job':captures[0][0]==initial_rid,'ready_worker_count':len(ready_workers),'finals':v.finals,'final_digest':hashlib.sha256(v.text.encode()).hexdigest(),'final_edits':h.edit(h.normalize(ref,False),h.normalize(v.text,False)),'memory_start_physical_commit_gib':start_memory,'memory_min_physical_commit_gib':low}
    finally:
        c.close(30)
        try:w.close()
        except tk.TclError:pass
        try:
            if w._refresh_timer is not None:root.after_cancel(w._refresh_timer)
            root.destroy()
        except tk.TclError:pass
    # WarmRuntime.close intentionally returns False while its actual model
    # disposal thread is still running; wait for real disposal, not a flag reset.
    deadline=time.monotonic()+30
    while not c.close(1):
        if time.monotonic()>=deadline:raise RuntimeError("bounded actual model disposal wait")
        time.sleep(.05)
    assert not c.warm_runtime.warm and not c.warm_runtime.disposing
    (stage/(mode+'.json')).write_text(json.dumps(result,indent=2),encoding='utf8')


def main(stage):
    assert stage.is_relative_to(ROOT/'data/workspace/_tmp') and stage.drive.lower()=='d:'
    assert stage.name=='f8-release-prewarm-20261228'
    for name,digest in BASELINES.items():
        content=subprocess.check_output(['git','show',f'{BASE}:source/engine/{name}.py'],cwd=ROOT)
        assert hashlib.sha256(content).hexdigest()==digest
        (stage/(name+'.baseline.py')).write_bytes(content)
    env=os.environ.copy();env.update(TEMP=str(stage),TMP=str(stage),PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
    results=[]
    for mode in ('baseline','candidate'):
        memory(9);time.sleep(2);memory(9)
        with (stage/(mode+'.stderr')).open('wb') as err:
            p=subprocess.Popen([sys.executable,'-B',__file__,str(stage),'--arm',mode],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            # Worker has bounded waits and gracefully closes its own model on
            # resource failure; do not terminate unrelated processes.
            assert p.wait()==0,mode+' actual worker failed'
        results.append(json.loads((stage/(mode+'.json')).read_text('utf8')))
    assert results[0]['fixture_sha256']==results[1]['fixture_sha256'] and results[0]['final_digest']==results[1]['final_digest']
    (stage/'actual-result.json').write_text(json.dumps({'scope':'actual Tk, original pinned local model, same public PCM only, no physical device/key or clipboard, research resource floor9GiB and running floor6.01GiB','results':results},indent=2),encoding='utf8')
    print(json.dumps(results,ensure_ascii=True))


if __name__=='__main__':
    stage=Path(sys.argv[1]).resolve()
    arm(stage,sys.argv[3]) if len(sys.argv)==4 and sys.argv[2]=='--arm' else main(stage)
