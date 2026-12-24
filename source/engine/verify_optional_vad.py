"""Same original public PCM, same resident Sherpa stream with/without optional VAD."""
import json
import sys
import time
from session import SpeechSession
from silero_vad import SileroVad
from verify_local_engine import Stream
from verify_natural_endpoint import ROOT, WORK, digest, require_d, memory_floor, verified_inputs, normalized, edit
from verify_natural_vad import MODEL_SHA, MODEL_SIZE


def main(samples, model, output):
    samples,model,output=map(require_d,(samples,model,output))
    assert output.is_relative_to(WORK) and output.parent.is_dir() and not output.exists()
    first=memory_floor(8);time.sleep(5);second=memory_floor(8)
    assert model.stat().st_size==MODEL_SIZE and digest(model)==MODEL_SHA
    _,items=verified_inputs(samples)
    memory_floor(8)
    stream=None
    minimum=min(first,second)
    rows=[]
    try:
        stream=Stream(samples/"zipformer-98590b7",output.parent)
        minimum=min(minimum,memory_floor(6.01))
        vad=SileroVad.from_model(model)
        minimum=min(minimum,memory_floor(6.01))
        for row,pcm,_,reference in items:
            passes=[]
            partial_texts=[]
            for enabled in (False,True):
                start=time.perf_counter()
                s=SpeechSession("vad_%d_%d"%(len(rows),enabled),stream,vad=vad if enabled else None)
                assert s.start()==[]
                events=[]
                for pos in range(0,len(pcm),640):
                    minimum=min(minimum,memory_floor(6.01))
                    ev=s.feed(pcm[pos:pos+640])
                    assert not any(e.committable or e.phase in ("final","error","cancelled") for e in ev)
                    events.extend(ev)
                assert s.state=="active"
                before=len(events)
                events.extend(s.finish())
                assert events[-1].phase=="final" and sum(e.committable for e in events)==1
                assert [e.sequence for e in events]==list(range(1,len(events)+1))
                partial=[e for e in events if e.phase=="partial"]
                chain=partial+[events[-1]]
                assert [e.replaces for e in chain]==[None]+[e.sequence for e in chain[:-1]]
                partial_texts.append([e.text for e in chain])
                side=[e for e in events if e.source=="vad"]
                assert all(not e.committable and not e.text and e.replaces is None for e in side)
                assert bool(side)==enabled
                a=normalized(reference,row["cohort"]=="ascend")
                b=normalized(events[-1].text,row["cohort"]=="ascend")
                passes.append({"vad_enabled":enabled,"reference_units":len(a),"edit_errors":edit(a,b),
                    "partial_events":len(partial),"committable_events":1,
                    "stream_segments":sum(e.phase=="segment" for e in events[:before]),
                    "finish_segments":sum(e.phase=="segment" for e in events[before:]),
                    "activity_events":sum(e.phase=="activity" for e in side),
                    "segments":[{"start_sample":e.observation.start_sample,"end_sample":e.observation.end_sample,
                    "at_sample":e.observation.at_sample,"before_finish":i<before} for i,e in enumerate(events) if e.phase=="segment"],
                    "processing_wall_ms":round((time.perf_counter()-start)*1000,2)})
            assert partial_texts[0]==partial_texts[1]
            rows.append({**row,"recognition_sequence_identical":True,"passes":passes})
        cancel=SpeechSession("vad_cancel",stream,vad=vad)
        cancel.start()
        assert not any(e.committable for e in cancel.feed(items[0][1][:640]))
        end=cancel.cancel()
        assert len(end)==1 and end[0].phase=="cancelled" and not end[0].committable
        assert stream.p is None and not vad.active and not vad.buffer
        minimum=min(minimum,memory_floor(6.01))
        result={"scope":"five existing public fixtures; 20ms original PCM non-real-time; no physical microphone or key",
                "model_sha256":MODEL_SHA,"start_ram_gib":[round(first,2),round(second,2)],
                "min_ram_gib":round(minimum,2),"cancel_closed_both":True,
                "no_midstream_commit":True,"results":rows}
        output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        print(json.dumps({"rows":len(rows),"identical_sequences":len(rows),"min_ram":result["min_ram_gib"],
                          "stream_segments":sum(r["passes"][1]["stream_segments"] for r in rows),
                          "finish_segments":sum(r["passes"][1]["finish_segments"] for r in rows)}))
    finally:
        if stream:stream.close()


if __name__=="__main__":
    try:
        main(*sys.argv[1:])
    except BaseException as exc:
        print("RESEARCH_STOP",type(exc).__name__,file=sys.stderr)
        raise SystemExit(1)
