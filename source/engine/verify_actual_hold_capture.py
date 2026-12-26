"""Actual native dual model through the original local Tk hold gesture.

Frozen public data only. Do not start a real microphone, keyboard hook,
clipboard write or another inference pipeline. Measure injected source
start to stable streaming prefix, software release to final and display.
"""
import json,sys,threading,time,tkinter as tk
from pathlib import Path
from input_window import Replay, Window, ROOT, SAMPLES
from microphone_window import controller
from test_input_window import wait
from verify_natural_endpoint import verified_inputs, verify_model, require_d
import verify_local_engine as h


def main(out,prepare=False):
    out=require_d(out)
    if not out.is_relative_to(ROOT/"data/workspace"):
        raise ValueError("workspace evidence path required")
    assert not out.exists()
    pre=h.memory_floor(10)
    _,items=verified_inputs(SAMPLES,include_all=True)
    verify_model(SAMPLES)
    rows=[]
    for cohort,index in (("aishell",2),("ascend",0)):
        # Separate short native sessions; no simultaneous model pairs.
        floor=h.memory_floor(10)
        row,pcm,_,ref=next(x for x in items if x[0]["cohort"]==cohort and x[0]["index"]==index)
        assert 3200<=len(pcm)<=32000*15
        sent=threading.Event();clock={};events=[];copied=[]
        def source(rid,callback,cancel,stop):
            clock["capture_begin"]=time.perf_counter()
            Replay(pcm)(rid,callback,cancel)
            sent.set()
            while not (cancel.is_set() or stop.is_set()):cancel.wait(.01)
        c=controller(None,None,enable_refiner=True,source=source)
        original=c._event
        def observed(job,event):
            original(job,event)
            events.append((time.perf_counter(),event))
        c._event=observed
        root=tk.Tk();root.withdraw();w=Window(root,c,live=True,dual=True,copy_sink=copied.append)
        try:
            assert c.job is None and root.bind("<KeyPress-F8>") and root.bind("<KeyRelease-F8>")
            prepared_id=None
            if prepare:
                clock["prepare_start"]=time.perf_counter()
                w.prepare.invoke()
                wait(lambda:c.snapshot().state in ("prepared","error"),root,timeout=60)
                assert c.snapshot().state=="prepared" and not sent.is_set() and not c.job["bytes"]
                assert "capture_begin" not in clock
                clock["prepare_ready"]=time.perf_counter()
                prepared_id=c.snapshot().request_id
                wait(lambda:str(w.start.cget("state"))=="normal",root,timeout=3)
            clock["pressed"]=time.perf_counter()
            gesture="button" if prepare and cohort=="ascend" else "f8"
            if gesture=="button":w.start.invoke()
            else:assert w.press_to_record()=="break"
            if prepare:assert c.snapshot().request_id==prepared_id
            wait(lambda:sent.is_set() or c.snapshot().state=="error",root,timeout=60)
            assert sent.is_set(),c.snapshot().error
            assert c.snapshot().state=="recording" and c.snapshot().finals==0
            assert c.job["bytes"]==len(pcm)
            assert not w.copy_result()
            clock["release"]=time.perf_counter()
            if gesture=="button":w.stop.invoke()
            else:assert w.release_to_finish()=="break"
            wait(lambda:not c.job["worker"].is_alive(),root,timeout=30)
            wait(lambda:str(w.copy.cget("state"))=="normal" or c.snapshot().state=="error",root,timeout=3)
            v=c.snapshot()
            assert (v.state,v.finals,v.drafts,v.final_source)==("final",1,1,"refiner"),(v.state,v.final_source,v.error)
            assert w.text.get("1.0","end-1c")==v.text
            assert copied==[]
            w.copy.invoke()
            assert copied==[v.text]
            partials=[(t,e) for t,e in events if e.phase=="partial"]
            draft=next((t,e) for t,e in events if e.phase=="draft")
            final=next((t,e) for t,e in events if e.phase=="final")
            assert sum(e.committable for _,e in events)==1 and partials
            mixed=cohort=="ascend"
            normalize=lambda text:h.normalize(text,mixed)
            normalized_draft=normalize(draft[1].text)
            stable=next((t for j,(t,e) in enumerate(partials) if normalize(e.text) and
                         normalized_draft[:len(normalize(e.text))]==normalize(e.text) and
                         all(normalize(z.text)[:len(normalize(e.text))]==normalize(e.text) for _,z in partials[j:])),None)
            units=normalize(ref)
            assert c.close()
            rows.append(dict(cohort=cohort,index=index,fixture_sha256=row["audio_sha256"],
                            audio_ms=row["duration_ms"],duration_units=len(units),
                            gesture=gesture,
                            prepare_to_ready_ms=round((clock["prepare_ready"]-clock["prepare_start"])*1000,2) if prepare else None,
                            same_prepared_request=bool(prepare and prepared_id==v.request_id),
                            no_capture_during_prepare=bool(prepare),
                            press_to_capture_ms=round((clock["capture_begin"]-clock["pressed"])*1000,2),
                            capture_to_first_partial_ms=round((partials[0][0]-clock["capture_begin"])*1000,2),
                            capture_to_first_stable_stream_prefix_ms=round((stable-clock["capture_begin"])*1000,2) if stable else None,
                            software_release_to_draft_ms=round((draft[0]-clock["release"])*1000,2),
                            software_release_to_final_ms=round((final[0]-clock["release"])*1000,2),
                            stream_edits=h.edit(units,normalized_draft),final_edits=h.edit(units,normalize(v.text)),
                            partials=len(partials),draft_count=v.drafts,final_count=v.finals,final_source=v.final_source,
                            copy_exactly_once=True,display_exact_final=True,accepted_pcm_bytes=len(pcm),
                            preflight_gib=round(floor,3),min_monitored_gib=round(c.monitor_low[0],3),closed=True))
            print(json.dumps(rows[-1],ensure_ascii=True),flush=True)
        finally:c.close(30);w.close()
        h.memory_floor(6.01)
    out.write_text(json.dumps({"prepared":prepare,"scope":"Actual original mic factory, Tk local F8 software gesture, two frozen public recordings, no physical mic/key/system clipboard; only aggregate timing and errors","preflight_gib":pre,"rows":rows},indent=2),encoding="utf8")


if __name__=="__main__":main(Path(sys.argv[1]),prepare="--prepare" in sys.argv[2:])
