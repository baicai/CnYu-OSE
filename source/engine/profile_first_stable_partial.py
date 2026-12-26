"""Decompose original real prepared Tk path without changing the model or its output.

Public fixed PCM only. Timing probes wrap existing capture callback, queue.get,
adapter read/chunk and Tk refresh. No transcript/raw audio saved.
"""
import gc,io,json,sys,threading,time,tkinter as tk
from pathlib import Path
from input_window import Window,Replay,ROOT,SAMPLES
from microphone_window import controller
from test_input_window import wait
from verify_natural_endpoint import verified_inputs,verify_model,require_d
import verify_local_engine as h

def metadata(candidate=False):
    # Read top-level ONNX ModelProto metadata_props (field 14) by seeking
    # past the graph. No ONNX runtime/model initialization or large read.
    p=SAMPLES/"zipformer-98590b7"/"encoder-epoch-99-avg-1.int8.onnx"
    expected="8fa764187a261844f859d7143ebaa563af5d10adfece4c18a8f414c88cba2a9b"
    if candidate:
        p=Path("D:/models/CnYu-OSE/x-asr-160ms-zh-en-int8-2026-06-05/encoder.int8.onnx")
        expected="aad87c04ae3a6332f14560f602b830bafa669e6d8f0db9879debc7c5071765c8"
    assert h.sha(p)==expected
    def varint(f):
        n=0
        for shift in range(0,70,7):
            b=f.read(1)
            if not b:raise EOFError
            n|=(b[0]&127)<<shift
            if b[0]<128:return n
        raise ValueError("varint")
    entries={}
    with p.open("rb") as f:
        end=p.stat().st_size
        while f.tell()<end:
            key=varint(f);field,wire=key>>3,key&7
            if wire==0:varint(f)
            elif wire in (1,5):f.seek(8 if wire==1 else 4,1)
            elif wire==2:
                n=varint(f)
                assert f.tell()+n<=end
                if field!=14:f.seek(n,1);continue
                assert n<=65536
                child=io.BytesIO(f.read(n));entry={}
                while child.tell()<n:
                    k=varint(child);assert k&7==2
                    size=varint(child);assert child.tell()+size<=n
                    entry[k>>3]=child.read(size).decode("utf8")
                entries[entry[1]]=entry[2]
            else:raise ValueError(wire)
    assert (entries["model_type"],entries["T"],entries["decode_chunk_len"])==(("zipformer2","29","16") if candidate else ("zipformer","39","32"))
    return {"sha256":expected,"metadata":entries}

def ms(a,b):return round((b-a)*1000,3)

def checkpoint(out,evidence):
    out.write_text(json.dumps(evidence,indent=2),encoding="utf8")

def cohort_preflight(out,evidence,cohort,check):
    try:return check(10)
    except RuntimeError as exc:
        evidence["blocked_cohort"]=cohort
        evidence["blocked_reason"]=str(exc)
        checkpoint(out,evidence)
        raise

def main(out):
    out=require_d(out)
    assert out.is_relative_to(ROOT/"data/workspace") and not out.exists()
    first=h.memory_floor(10)
    _,items=verified_inputs(SAMPLES,include_all=True);verify_model(SAMPLES)
    rows=[]
    Base=h.Stream
    evidence={"scope":"Actual prepared dual native Tk path with paced public 20ms PCM; worker readiness/decodes and Tk widget text update, not physical mic/display; no text/audio stored","preflight_gib":first,"encoder":metadata(),"complete":False,"rows":rows}
    for cohort,index in (("aishell",2),("ascend",0)):
        gc.collect()
        floor=cohort_preflight(out,evidence,cohort,h.memory_floor)
        row,pcm,_,ref=next(x for x in items if x[0]["cohort"]==cohort and x[0]["index"]==index)
        frames=[];consumed=[];requests=[];events=[];renders=[];clock={};sent=threading.Event()
        class ProbeStream(Base):
            def chunk(self,chunk):
                r={"adapter_begin":time.perf_counter()}
                self.current=r
                try:
                    text=super().chunk(chunk)
                    r.update(adapter_end=time.perf_counter(),text=text)
                    requests.append(r);return text
                finally:self.current=None
            def read(self,seconds):
                reply=super().read(seconds)
                r=getattr(self,"current",None)
                if r is not None:r.update(received=time.perf_counter(),decode_count=reply["decode_count"],worker_wall_ms=reply["worker_wall_ms"],worker_cpu_ms=reply["worker_cpu_ms"])
                return reply
        class ProbeWindow(Window):
            def refresh(self):
                super().refresh()
                v=self.controller.snapshot()
                if v.state=="recording" and v.text and v!=getattr(self,"probe_last",None):
                    # Read widget to ensure exact text is displayed. This is
                    # Tk widget update time, not physical screen paint time.
                    if self.text.get("1.0","end-1c")==v.text:
                        renders.append((time.perf_counter(),v.text))
                        self.probe_last=v
        def source(rid,cb,cancel,stop):
            clock["capture"]=time.perf_counter()
            def observed(rid,chunk):
                t=time.perf_counter()
                frames.append((t,len(chunk)))
                return cb(rid,chunk)
            Replay(pcm)(rid,observed,cancel);sent.set()
            while not(cancel.is_set() or stop.is_set()):cancel.wait(.01)
        h.Stream=ProbeStream
        c=controller(None,None,source=source,enable_refiner=True)
        old_event=c._event
        def event(job,e):
            old_event(job,e);events.append((time.perf_counter(),e))
        c._event=event
        root=tk.Tk();root.withdraw();w=ProbeWindow(root,c,live=True,dual=True,copy_sink=lambda text:None)
        try:
            w.prepare.invoke();wait(lambda:c.snapshot().state in ("prepared","error"),root,timeout=60)
            assert c.snapshot().state=="prepared" and not frames
            q=c.job["q"];get=q.get
            def observed_get(*a,**kw):
                item=get(*a,**kw);consumed.append(time.perf_counter());return item
            q.get=observed_get
            w.press_to_record();wait(sent.is_set,root,timeout=60)
            assert c.snapshot().state=="recording" and c.job["bytes"]==len(pcm)
            w.release_to_finish();wait(lambda:not c.job["worker"].is_alive(),root,timeout=30)
            assert len(consumed)==len(frames)==len(requests)
            v=c.snapshot();assert (v.state,v.finals,v.final_source)==("final",1,"refiner")
            draft=next(e for _,e in events if e.phase=="draft")
            partials=[(t,e) for t,e in events if e.phase=="partial"];assert partials
            normalize=lambda text:h.normalize(text,cohort=="ascend")
            stable_t,stable_event=next((t,e) for j,(t,e) in enumerate(partials) if normalize(e.text) and normalize(draft.text)[:len(normalize(e.text))]==normalize(e.text) and all(normalize(z.text)[:len(normalize(e.text))]==normalize(e.text) for _,z in partials[j:]))
            raw_index=next(i for i,r in enumerate(requests) if r["text"].strip())
            stable_index=next(i for i,r in enumerate(requests) if r["text"].strip()==stable_event.text)
            first_decode=next(i for i,r in enumerate(requests) if r["decode_count"])
            stable_render=next(t for t,text in renders if normalize(text)[:len(normalize(stable_event.text))]==normalize(stable_event.text))
            def measure(i):
                r=requests[i];cap=clock["capture"];frame_time=frames[i][0]
                return {"frame_index_1based":i+1,"pcm_ms":sum(size for _,size in frames[:i+1])/32,
                        "capture_to_callback_ms":ms(cap,frame_time),
                        "capture_schedule_lag_ms":round(ms(cap,frame_time)-sum(size for _,size in frames[:i+1])/32,3),
                        "callback_to_queue_get_ms":ms(frame_time,consumed[i]),
                        "queue_get_to_adapter_begin_ms":ms(consumed[i],r["adapter_begin"]),
                        "adapter_request_ms":ms(r["adapter_begin"],r["received"]),
                        "sdk_worker_wall_ms":round(r["worker_wall_ms"],3),
                        "sdk_worker_cpu_ms":round(r["worker_cpu_ms"],3),
                        "adapter_minus_worker_wall_ms":round(ms(r["adapter_begin"],r["received"])-r["worker_wall_ms"],3),
                        "capture_to_raw_response_ms":ms(cap,r["received"]),
                        "decode_count":r["decode_count"]}
            result={"cohort":cohort,"index":index,"fixture_sha256":row["audio_sha256"],"frames":len(frames),
                    "total_decodes":sum(r["decode_count"] for r in requests),
                    "first_decode":measure(first_decode),"first_nonempty_raw":measure(raw_index),"first_stable_raw":measure(stable_index),
                    "capture_to_first_partial_ms":ms(clock["capture"],partials[0][0]),
                    "capture_to_stable_event_ms":ms(clock["capture"],stable_t),
                    "stable_raw_to_event_ms":ms(requests[stable_index]["received"],stable_t),
                    "capture_to_stable_widget_ms":ms(clock["capture"],stable_render),
                    "stable_event_to_widget_ms":ms(stable_t,stable_render),
                    "max_callback_to_queue_get_ms":max(ms(t,read) for (t,_),read in zip(frames,consumed)),
                    "max_adapter_request_ms":max(ms(r["adapter_begin"],r["received"]) for r in requests),
                    "nondecode_median_worker_wall_ms":round(sorted(r["worker_wall_ms"] for r in requests if not r["decode_count"])[sum(not r["decode_count"] for r in requests)//2],3),
                    "units":len(normalize(ref)),"stream_edits":h.edit(normalize(ref),normalize(draft.text)),"final_edits":h.edit(normalize(ref),normalize(v.text)),
                    "preflight_gib":round(floor,3),"min_monitored_gib":round(c.monitor_low[0],3),"closed":c.close()}
            rows.append(result);print(json.dumps(result),flush=True)
        finally:c.close(30);w.close();h.Stream=Base
        del w,root,c;gc.collect()
        checkpoint(out,evidence)
        h.memory_floor(6.01)
    evidence["complete"]=True
    checkpoint(out,evidence)
if __name__=="__main__":
    if sys.argv[1:]==["--metadata"]:print(json.dumps({"incumbent":metadata(),"x_asr_existing":metadata(True)},indent=2))
    elif len(sys.argv)==2:main(Path(sys.argv[1]))
    else:raise SystemExit("expected --metadata or an evidence output path")
