"""Real pinned recognizers/actual Tk controls, two distinct public PCM recordings.
No physical microphone, keyboard hook, system clipboard, or new model install.
"""
import json,sys,time,threading,tkinter as tk
from pathlib import Path
from input_window import Replay,Window,ROOT,SAMPLES
from microphone_window import controller
from test_input_window import wait
from verify_natural_endpoint import verified_inputs,require_d,verify_model
import verify_local_engine as h

def main(out,dual=False):
    out=require_d(out);assert out.is_relative_to(ROOT/'data/workspace') and not out.exists()
    h.memory_floor(9 if dual else 8);verify_model(SAMPLES)
    _,items=verified_inputs(SAMPLES,include_all=True)
    selected=[next(x for x in items if x[0]['cohort']==cohort and x[0]['index']==index) for cohort,index in [('aishell',2),('ascend',0)]]
    rows=[];clock={};sent=threading.Event();current=[selected[0]];copied=[]
    def source(rid,cb,cancel,stop):
        clock['capture']=time.perf_counter();Replay(current[0][1])(rid,cb,cancel);sent.set()
        while not (cancel.is_set() or stop.is_set()):cancel.wait(.01)
    # Actual cold path remains independently callable, same original runtime factory.
    for product in (False,True):
        c=controller(None,None,enable_refiner=dual,source=source,product_mode=product)
        root=tk.Tk();root.withdraw();w=Window(root,c,live=True,dual=dual,copy_sink=copied.append)
        try:
            if product:
                clock['prewarm']=time.perf_counter();root.after_idle(c.prepare)
                wait(lambda:c.snapshot().state in ('prepared','error'),root,timeout=60)
                assert c.snapshot().state=='prepared' and 'capture' not in clock
                prewarm_ms=(time.perf_counter()-clock['prewarm'])*1000
            else:prewarm_ms=None
            for index in range(2):
                current[0]=selected[index];sent.clear();clock.pop('capture',None)
                wait(lambda:str(w.start.cget('state'))=='normal',root)
                t=time.perf_counter();w.start.invoke();wait(lambda:sent.is_set() or c.snapshot().state=='error',root,timeout=60)
                assert sent.is_set(),c.snapshot();assert c.job['bytes']==len(current[0][1]);assert c.stop()
                wait(lambda:not c.job['worker'].is_alive(),root,timeout=30)
                v=c.snapshot();assert (v.state,v.finals)==('final',1),v
                wait(lambda:str(w.copy.cget('state'))=='normal',root)
                assert w.text.get('1.0','end-1c')==v.text
                norm=lambda x:h.normalize(x,index==1)
                text_digest=__import__("hashlib").sha256(v.text.encode("utf8")).hexdigest()
                row=dict(text_sha256=text_digest,mode=('warm-reused' if index else 'prepared-first') if product else 'cold-start',source='refiner' if dual else 'stream',click_to_capture_ms=round((clock['capture']-t)*1000,2),prewarm_ms=round(prewarm_ms,2) if prewarm_ms else None,fixture_sha256=current[0][0]['audio_sha256'],final_edits=h.edit(norm(current[0][3]),norm(v.text)),finals=v.finals,final_source=v.final_source,request_id=v.request_id,retained=bool(product and c.warm_runtime.warm),worker_pid=c.warm_runtime.slot[0][0].p.pid if product else None,refiner_pid=c.warm_runtime.slot[0][1].p.pid if product and dual else None,min_available_gib=c.monitor_low[0]);rows.append(row);print(json.dumps(row),flush=True)
                if product:
                    assert row["text_sha256"]==rows[index]["text_sha256"],("warm output differs from separate cold session",index)
                    if index==1:
                        assert rows[-1]["worker_pid"]==rows[-2]["worker_pid"] and rows[-1]["refiner_pid"]==rows[-2]["refiner_pid"]
                        assert rows[-1]["request_id"]!=rows[-2]["request_id"]
                if not product:clock.pop('capture',None)
            if product:assert c.warm_runtime.warm
        finally:
            w.close();wait(lambda:c.close(.01),timeout=30)
            try:root.destroy()
            except tk.TclError:pass
    assert copied==[]
    out.write_text(json.dumps({'scope':'real pinned local models/Tk, public PCM only, no physical microphone or clipboard','rows':rows},indent=2),encoding='utf8')
if __name__=='__main__':main(Path(sys.argv[1]),'--dual' in sys.argv[2:])
