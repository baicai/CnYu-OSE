"""Evaluate unchanged MIT CapsWriter Paraformer core with the existing small model.
No client, server socket, hotkey, history, external audio or new model.
"""
import importlib.util, json, logging, sys, time, types
from pathlib import Path
from session import SpeechSession
from verify_natural_endpoint import ROOT, WORK, digest, require_d, memory_floor, verified_inputs, normalized, edit

UPSTREAM="84912d5218ee5e51e216c54dc15a1cb0f466eb76"
VENDOR=ROOT/"source/vendor/capswriter-84912d"
FILES={"asr_engine.py":"c5a64b8e435f0be62db05af2534359cb118eb245d0bb348e3dda06051342631b",
       "base.py":"fc3d6cd8c53f9275e23a6d288bc64cb1f030b327145993c36db2f4882b10b483",
       "LICENSE":"a79d5745b690b0ea72608cf1d1ac86626c9400e3e4111eb1cf7d1b98b8b3dfd1"}
MODEL={"model.int8.onnx":"3ef6c19369b912f7caf3cef8e545c5ccd1a33d9d7ec792a46668dc41c4b229ec",
       "tokens.txt":"4b2d964e18b9cf139b473003b6698fb2ed9a2a5ec55b93daa677b28f578897aa"}
SELECT={"aishell":(1,6),"ascend":(0,3)}


def load_core():
    # No upstream package initializers, socket, multiprocessing worker, tray,
    # global keys or client. Only adapter dependency is a no-output std logger.
    for f,h in FILES.items():assert digest(VENDOR/f)==h
    for name in ("core","core.server","core.server.engines","core.server.engines.paraformer_onnx"):
        assert name not in sys.modules
        m=types.ModuleType(name);m.__path__=[];sys.modules[name]=m
    log=logging.getLogger("capswriter_pure_research");log.addHandler(logging.NullHandler());log.propagate=False
    sys.modules["core"].get_logger=lambda _:log
    def load(name,file):
        spec=importlib.util.spec_from_file_location(name,VENDOR/file)
        mod=importlib.util.module_from_spec(spec);sys.modules[name]=mod;spec.loader.exec_module(mod);return mod
    load("core.server.engines.base","base.py")
    return load("core.server.engines.paraformer_onnx.asr_engine","asr_engine.py")


class Batch:
    def __init__(self,engine,np):self.engine,self.np=engine,np;self.data=bytearray();self.calls=0
    def start(self):self.data.clear()
    def chunk(self,pcm):self.data.extend(pcm);return ""
    def finish(self):
        self.calls+=1
        self.stream=self.engine.create_stream()
        self.stream.accept_waveform(16000,self.np.frombuffer(self.data,dtype="<i2").astype(self.np.float32)/32768)
        self.engine.decode_stream(self.stream)
        self.data.clear();return self.stream.result.text
    def close(self):self.data.clear()


def main(samples, model, output):
    samples,model,output=map(require_d,(samples,model,output))
    assert output.is_relative_to(WORK) and output.parent.is_dir() and not output.exists()
    first=memory_floor(8);time.sleep(5);second=memory_floor(8)
    for f,h in MODEL.items():assert digest(model/f)==h
    old=json.loads((model/"paraformer-measurements.json").read_text(encoding="utf8"))
    assert old["source_sha256"]==MODEL and old["threads"]==2
    baseline={x["bytes_sha256"]:x for c in old["cohorts"].values() for x in c["rows"]}
    _,items=verified_inputs(samples,include_all=True)
    selected=[x for x in items if x[0]["index"] in SELECT[x[0]["cohort"]]]
    assert len(selected)==4
    for row,_,_,_ in selected:assert row["audio_sha256"] in baseline
    memory_floor(8)
    import numpy as np
    import sherpa_onnx
    assert sherpa_onnx.__version__=="2.0.1"
    mod=load_core()
    t=time.perf_counter()
    engine=mod.ParaformerEngine(mod.ParaformerConfig(paraformer=str(model/"model.int8.onnx"),tokens=str(model/"tokens.txt"),num_threads=2))
    cold=(time.perf_counter()-t)*1000
    rows=[];minimum=memory_floor(6.01)
    try:
        assert {x.name for x in engine.capabilities}=={"ASR","TIMESTAMPS"}
        for row,pcm,_,ref in selected:
            minimum=min(minimum,memory_floor(6.01))
            adapter=Batch(engine,np);s=SpeechSession("caps_%d"%len(rows),adapter)
            assert s.start()==[]
            for pos in range(0,len(pcm),640):
                minimum=min(minimum,memory_floor(6.01))
                assert s.feed(pcm[pos:pos+640])==[]
            assert adapter.calls==0
            t=time.perf_counter();events=s.finish();ms=(time.perf_counter()-t)*1000
            assert len(events)==1 and events[0].committable and adapter.calls==1 and not adapter.data
            mixed=row["cohort"]=="ascend"
            a=normalized(ref,mixed);b=normalized(events[0].text,mixed);edits=edit(a,b)
            prior=baseline[row["audio_sha256"]];assert len(a)==prior["ref_units"]
            tokens,timestamps=adapter.stream.result.tokens,adapter.stream.result.timestamps
            assert len(tokens)==len(timestamps)
            rows.append({**row,"reference_units":len(a),"edits":edits,"prior_direct_sherpa_edits":prior["edits"],
                         "finish_ms":round(ms,2),"committable_events":1,"tokens":len(tokens),
                         "timestamp_available":bool(timestamps),"timestamp_monotonic":all(x<=y for x,y in zip(timestamps,timestamps[1:])) if timestamps else None})
        cancel_adapter=Batch(engine,np);ss=SpeechSession("caps_cancel",cancel_adapter)
        ss.start();ss.feed(selected[0][1][:640]);assert ss.cancel()[0].phase=="cancelled"
        assert not cancel_adapter.data and cancel_adapter.calls==0
        minimum=min(minimum,memory_floor(6.01))
    finally:engine.cleanup()
    result={"scope":"unchanged pinned CapsWriter pure wrapper with existing small model; not the release default large model; offline final only",
            "upstream":UPSTREAM,"source_hashes":FILES,"model_hashes":MODEL,"sdk":"sherpa-onnx 2.0.1",
            "start_ram_gib":[round(first,2),round(second,2)],"min_running_ram_gib":round(minimum,2),
            "engine_cold_ms":round(cold,2),"cancel_no_inference":True,"rows":rows}
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(json.dumps({"completed":len(rows),"edits":[(x["edits"],x["prior_direct_sherpa_edits"]) for x in rows],"minimum_ram":minimum}))


if __name__=="__main__":
    try:main(*sys.argv[1:])
    except BaseException as e:
        print("RESEARCH_STOP",type(e).__name__,str(e)[:400],file=sys.stderr)
        raise SystemExit(1)
