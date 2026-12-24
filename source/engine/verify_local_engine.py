"""Research harness; use pre-existing verified D-drive public WAVs only.

Usage: python -B source/engine/verify_local_engine.py samples_root native_root output.json [stream|stream-endpoint|refiner|dual]
Default stream only. Dual explicitly requires additional RAM headroom.
No audio/transcript/identifier content written to result. Existing adapters unchanged.
"""
import base64, ctypes, hashlib, importlib.util, io, json, os, queue, re, statistics
import subprocess, sys, threading, time, unicodedata, wave
from pathlib import Path
from session import SpeechSession

ROOT=Path(__file__).resolve().parents[2]
BENCH=ROOT/"source"/"benchmarks"
spec=importlib.util.spec_from_file_location("resident_fixture",BENCH/"benchmark-resident-funasr-ipc.py")
resident=importlib.util.module_from_spec(spec);spec.loader.exec_module(resident)
def require_d(p):
    return resident.require_d_research_path(p)
def memory_floor(min_gib):
    class MS(ctypes.Structure):
        _fields_=[("dwLength",ctypes.c_ulong),("dwMemoryLoad",ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ("ullTotalPhys","ullAvailPhys","ullTotalPageFile","ullAvailPageFile","ullTotalVirtual","ullAvailVirtual","ullAvailExtendedVirtual")]
    m=MS();m.dwLength=ctypes.sizeof(m)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    avail=m.ullAvailPhys/1024**3
    if avail<min_gib:raise RuntimeError("research RAM floor %.2f of %d GiB"%(avail,min_gib))
    return avail
def sha(p):
    return resident.sha(p)
def normalize(s,mixed):
    s=unicodedata.normalize("NFKC",s).casefold()
    if mixed:
        return re.findall(r"[\u3400-\u9fff]|[a-z]+(?:'[a-z]+)?|[0-9]+",s.replace("\u2019","'"))
    return [c for c in s if not c.isspace() and not unicodedata.category(c).startswith(("P","Z"))]
def edit(a,b):
    d=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        q=[i]
        for j,y in enumerate(b,1):
            q.append(min(d[j]+1,q[j-1]+1,d[j-1]+(x!=y)))
        d=q
    return d[-1]

class Stream:
    def __init__(self,model,temp,observe_endpoint=False):
        self.model=require_d(model);self.temp=require_d(temp);self.p=None;self.q=queue.Queue();self.observe_endpoint=observe_endpoint;self.endpoint_chunks=[];self.endpoint_finish=False;self.chunks=0
        manifest=json.loads((model/"official-manifest.json").read_text(encoding="utf-8-sig"))
        assert len(manifest)==4
        for x in manifest:
            p=model/x["name"];assert p.stat().st_size==x["size"]
            if p.name=="tokens.txt":
                b=p.read_bytes();actual=hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
            else:actual=sha(p)
            assert actual==x["etag"]
        base=Path(os.environ.get("CNYU_OSE_OCTOP_ROOT",str(Path.home()/".octop-demo")))/"portable"
        env=os.environ.copy()
        env.update(PYTHONPATH=str(base/"packages"),PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1",PYTHONNOUSERSITE="1",
                   TEMP=str(temp),TMP=str(temp),HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",
                   OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2",MKL_NUM_THREADS="2")
        t=time.perf_counter()
        self.p=subprocess.Popen([str(base/"runtime"/"python.exe"),"-B",str(BENCH/"zipformer-stream-worker.py"),str(model)]+(["observe-endpoint"] if observe_endpoint else []),
             cwd=temp,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,
             encoding="utf-8",bufsize=1,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        def read():
            for line in self.p.stdout:self.q.put(line)
            self.q.put(None)
        threading.Thread(target=read,daemon=True).start()
        try:
            ready=self.read(45);self.cold=(time.perf_counter()-t)*1000
            assert ready["ready"] is True and ready["runtime"]=="2.0.1"
        except BaseException:
            self.close();raise
    def read(self,seconds):
        line=self.q.get(timeout=seconds)
        if line is None or len(line.encode("utf8"))>=65536:raise RuntimeError("worker response")
        response=json.loads(line)
        if "error" in response:raise RuntimeError("worker failed")
        return response
    def request(self,payload):
        self.p.stdin.write(json.dumps(payload)+"\n");self.p.stdin.flush()
        response=self.read(30)
        if self.observe_endpoint:
            assert isinstance(response.get("endpoint"),bool)
            if payload["action"]=="chunk":
                self.chunks+=1
                if response["endpoint"]:self.endpoint_chunks.append(self.chunks)
            elif payload["action"]=="finish":self.endpoint_finish=response["endpoint"]
        return response["text"]
    def start(self):
        self.chunks=0;self.endpoint_chunks=[];self.endpoint_finish=False
        assert self.request({"action":"start"})==""
    def chunk(self,pcm):return self.request({"action":"chunk","pcm":base64.b64encode(pcm).decode("ascii")})
    def finish(self):return self.request({"action":"finish"})
    def close(self):
        if self.p is None:return
        p=self.p
        try:
            try:
                if p.stdin:p.stdin.close()
            except (BrokenPipeError,OSError):pass
            try:p.wait(timeout=5)
            except subprocess.TimeoutExpired:p.terminate();p.wait(timeout=5)
        finally:self.p=None

def main(samples_root,native_root,out,mode="stream"):
    samples_root=require_d(samples_root);native_root=require_d(native_root);out=require_d(out)
    if mode not in ("stream","stream-endpoint","refiner","dual"):raise ValueError("invalid research profile")
    floor=9 if mode=="dual" else 8
    first_ram=memory_floor(floor);time.sleep(5);memory_floor(floor)
    if not out.parent.is_dir() or not out.is_relative_to((ROOT/"data"/"workspace").resolve()):raise ValueError("choose an existing dedicated D workspace directory")
    items=resident.fixture_payloads(samples_root)
    metadata={}
    for cohort in ('aishell-stratified-20261224','ascend-mixed-20261224'):
        rows=json.loads((samples_root/cohort/"samples.json").read_text(encoding="utf-8-sig"))
        metadata[cohort]={i["row_idx"]:i for i in rows}
    stream=None;native=None;results=[];faults={}
    try:
        native_cold=initial=stream_cold=None
        if mode in ("refiner","dual"):
            native=resident.Session(native_root);native_cold,initial=native.start()
            memory_floor(8 if mode=="dual" else 6)
        if mode in ("stream","stream-endpoint","dual"):
            stream=Stream(samples_root/"zipformer-98590b7",out.parent,mode=="stream-endpoint");stream_cold=stream.cold
            memory_floor(6)
        for i,x in enumerate(items):
            memory_floor(6)
            blob=base64.b64decode(x["wavBase64"],validate=True)
            assert hashlib.sha256(blob).hexdigest()==x["sha256"]
            with wave.open(io.BytesIO(blob),"rb") as w:
                assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,"NONE")
                pcm=w.readframes(w.getnframes())
            ref=metadata[x["cohort"]][x["row"]]["text"]
            mixed=x["cohort"].startswith("ascend")
            if mode=="refiner":
                response,ms=native.request({"requestId":"public-%d"%i,"wavBase64":x["wavBase64"]},deadline=30)
                assert response["requestId"]=="public-%d"%i and "error" not in response and response["text"].strip()
                units=normalize(ref,mixed)
                results.append({"cohort":x["cohort"],"row":x["row"],"fixture_sha256":x["sha256"],"seconds":len(pcm)/32000,
                    "units":len(units),"refiner_edits":edit(units,normalize(response["text"],mixed)),"refine_ms":ms,
                    "refiner_resources":response["resources"],"terminal_count":1})
                continue
            stats={}
            def refine(rid,received):
                assert received==pcm
                response,ms=native.request({"requestId":rid,"wavBase64":x["wavBase64"]},deadline=30)
                assert response["requestId"]==rid and "error" not in response
                stats.update(refine_ms=ms,refiner_resources=response["resources"])
                return response["text"]
            s=SpeechSession("public-%d"%i,stream,refine if mode=="dual" else None)
            assert s.start()==[]
            events=[];start=time.perf_counter()
            def record(e):events.append((time.perf_counter(),e))
            for j in range(0,len(pcm),640):
                if j%32000==0:memory_floor(6)
                chunk=pcm[j:j+640];target=start+(j+len(chunk))/32000
                time.sleep(max(0,target-time.perf_counter()))
                for e in s.feed(chunk):record(e)
            for e in s.finish(record):record(e)
            xs=[e for _,e in events]
            assert [e.sequence for e in xs]==list(range(1,len(xs)+1))
            assert all(e.request_id==s.request_id for e in xs)
            assert sum(e.committable for e in xs)==1 and xs[-1].phase=="final"
            if mode=="dual":
                assert xs[-2].phase=="draft" and xs[-1].replaces==xs[-2].sequence
                assert xs[-2].source=="stream" and xs[-1].source=="refiner" and s.buffer==b""
                draft=xs[-2].text
            else:
                assert xs[-1].source=="stream" and not any(e.phase=="draft" for e in xs)
                draft=xs[-1].text
            final=xs[-1].text;units=normalize(ref,mixed)
            if mode=="stream-endpoint":
                stats.update(endpoint_observed_in_chunks=len(stream.endpoint_chunks),endpoint_first_chunk=stream.endpoint_chunks[0] if stream.endpoint_chunks else None,endpoint_after_input_finished=stream.endpoint_finish,endpoint_policy="observe_only_sdk_defaults_no_reset")
            partials=[(t,e) for t,e in events if e.phase=="partial"]
            last=normalize(draft,mixed)
            stable=next((t for j,(t,e) in enumerate(partials) if normalize(e.text,mixed) and
                         last[:len(normalize(e.text,mixed))]==normalize(e.text,mixed) and
                         all(normalize(z.text,mixed)[:len(normalize(e.text,mixed))]==normalize(e.text,mixed) for _,z in partials[j:])),None)
            end=start+len(pcm)/32000
            results.append({"cohort":x["cohort"],"row":x["row"],"fixture_sha256":x["sha256"],
              "seconds":len(pcm)/32000,"partial_events":len(partials),
              "first_partial_from_clip_start_ms":(partials[0][0]-start)*1000 if partials else None,
              "first_stable_against_stream_draft_ms":(stable-start)*1000 if stable else None,
              "draft_after_planned_end_ms":(events[-2][0]-end)*1000 if mode=="dual" else None,
              "final_after_planned_end_ms":(events[-1][0]-end)*1000,
              "units":len(units),"stream_edits":edit(units,normalize(draft,mixed)),"refiner_edits":edit(units,normalize(final,mixed)) if mode=="dual" else None,
              "raw_text_changed":draft!=final,"scored_units_changed":normalize(draft,mixed)!=normalize(final,mixed),
              "terminal_count":1,**stats})
        if mode in ("stream","stream-endpoint","dual"):
            # Actual empty-input control, distinct from natural no-speech audio.
            empty=SpeechSession("empty",stream);assert empty.start()==[]
            assert empty.finish()[0].phase=="error" and stream.p is None
            faults["empty_input_no_commit"]=True
            # Actual cancellation after one verified existing PCM frame. No model/refiner request.
            memory_floor(6);stream=Stream(samples_root/"zipformer-98590b7",out.parent,mode=="stream-endpoint")
            first=base64.b64decode(items[0]["wavBase64"])
            with wave.open(io.BytesIO(first),"rb") as w:pcm=w.readframes(w.getnframes())
            cancel=SpeechSession("cancel",stream,lambda *a: (_ for _ in ()).throw(AssertionError("refiner called")))
            cancel.start();cancel.feed(pcm[:640]);assert cancel.cancel()[0].phase=="cancelled" and stream.p is None
            faults["cancel_worker_stopped_no_commit"]=True
        if mode=="dual":
            # Deliberately small deadline on original adapter; retire the timed-out worker.
            memory_floor(6);stream=Stream(samples_root/"zipformer-98590b7",out.parent,mode=="stream-endpoint")
            def timeout(rid,received):
                assert received==pcm
                try:native.request({"requestId":rid,"wavBase64":items[0]["wavBase64"]},deadline=.001)
                except queue.Empty:
                    assert native.close(force=True);faults["timeout_worker_stopped"]=True;raise
                raise AssertionError("fixture unexpectedly below 1 ms")
            s=SpeechSession("timeout",stream,timeout);s.start()
            for j in range(0,len(pcm),640):s.feed(pcm[j:j+640])
            terminal=s.finish();assert terminal[-1].phase=="error" and not any(e.committable for e in terminal)
            assert faults.get("timeout_worker_stopped") and stream.p is None
            faults["timeout_no_commit"]=True
        assert len(results)==4 and len({x["fixture_sha256"] for x in results})==4
        out.write_text(json.dumps({"scope":"4 pre-declared existing public fixtures, no physical microphone or key; streaming profiles use 20ms wall-clock PCM; fault controls not independent accuracy samples; no text stored","profile":mode,"initial_available_GiB":first_ram,"stream_cold_ms":stream_cold,"refiner_cold_ms":native_cold,"refiner_initial_resources":initial,"completed":results,"faults":faults,"natural_no_speech_not_tested":True},ensure_ascii=False,indent=2),encoding="utf8")
        print(json.dumps({"completed":len(results),"raw_changed":sum(x.get("raw_text_changed",False) for x in results),
            "score_changed":sum(x.get("scored_units_changed",False) for x in results),"faults":faults},ensure_ascii=False))
    finally:
        if stream:stream.close()
        if native:native.close(force=True)

if __name__=="__main__":
    if len(sys.argv) not in (4,5):raise SystemExit("expected 3 paths and optional profile")
    main(*(Path(x) for x in sys.argv[1:4]),mode=sys.argv[4] if len(sys.argv)==5 else "stream")
