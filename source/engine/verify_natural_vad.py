"""Explicit research-only VAD observation using official Silero v5.0 and Sherpa.

No ASR, no simulated silence, no generated speech, no automatic user final.
Public, hash-verified 20 original WAVs only. VAD events are observational side
data; the existing SpeechSession receives no text and emits no commit.
"""
import json
import sys
import time
from pathlib import Path
from session import SpeechSession
from verify_natural_endpoint import ROOT, WORK, digest, require_d, memory_floor, verified_inputs

MODEL_SHA = "6b99cbfd39246b6706f98ec13c7c50c6b299181f2474fa05cbc8046acc274396"
MODEL_SIZE = 2313101
SOURCE = "https://github.com/snakers4/silero-vad/raw/refs/tags/v5.0/files/silero_vad.onnx"


class VadObservation:
    """Adapt 20ms existing speech-session frames to the official 512 sample VAD.
    Segment events contain only times/counts. No synthesized recognition text.
    """
    def __init__(self, detector, np, rms, total, available):
        self.detector, self.np, self.rms, self.total = detector, np, rms, total
        self.min_available = available
        self.events, self.transitions = [], []
        self.buffer = bytearray()
        self.accepted = 0
        self.previous = False

    def start(self):
        self.detector.reset()

    def _segments(self, phase):
        while not self.detector.empty():
            segment = self.detector.front
            a = int(segment.start)
            b = a+len(segment.samples)
            assert 0 <= a < b <= self.total
            assert a >= self.events[-1]["end_sample"] if self.events else True
            self.events.append({"start_sample":a, "end_sample":b,
                                "start_ms":round(a/16,2), "end_ms":round(b/16,2),
                                "available_at_input_ms":round(self.accepted/16,2),
                                "phase":phase,
                                "availability_delay_after_segment_end_ms":round(max(0,self.accepted-b)/16,2),
                                "later_above_rms300_proxy_ms":sum(x>=300 for x in self.rms[(b+319)//320:])*20})
            self.detector.pop()

    def _accept(self, data):
        self.min_available = min(self.min_available, memory_floor(6))
        self.detector.accept_waveform(self.np.frombuffer(data,dtype='<i2').astype(self.np.float32)/32768)
        self.accepted += len(data)//2
        now = bool(self.detector.is_speech_detected())
        if now != self.previous:
            self.transitions.append({"input_ms":round(self.accepted/16,2),"speech_detected":now})
            self.previous = now
        self._segments("stream")

    def chunk(self, pcm):
        self.buffer.extend(pcm)
        while len(self.buffer)>=1024:
            block=bytes(self.buffer[:1024])
            del self.buffer[:1024]
            self._accept(block)
        return ""  # VAD is not a recognition source.

    def finalize_observation(self):
        # Any original short remainder is forwarded unchanged; SDK flush only.
        if self.buffer:
            block=bytes(self.buffer)
            self.buffer.clear()
            self._accept(block)
        assert self.accepted == self.total
        self.min_available = min(self.min_available,memory_floor(6))
        self.detector.flush()
        self._segments("explicit_flush")

    def finish(self):
        self.finalize_observation()
        return ""  # Never pretend a VAD span contains ASR text.

    def close(self):
        self.buffer.clear()
        self.detector.reset()


def main(samples_arg, model_arg, out_arg):
    samples = require_d(samples_arg)
    model = require_d(model_arg)
    out = require_d(out_arg)
    assert out.is_relative_to(WORK) and out.parent.is_dir() and not out.exists()
    start_a=memory_floor(8)
    time.sleep(5)
    start_b=memory_floor(8)
    origin=json.loads((model.parent/"origin.json").read_text(encoding="utf-8-sig"))
    assert model.name=="silero_vad.onnx" and origin["source"]==SOURCE and origin["tag"]=="v5.0"
    assert origin["sha256"]==MODEL_SHA and origin["size"]==MODEL_SIZE
    assert model.stat().st_size==MODEL_SIZE and digest(model)==MODEL_SHA
    _, items=verified_inputs(samples,include_all=True)
    memory_floor(8)
    import numpy as np
    import sherpa_onnx
    assert sherpa_onnx.__version__=="2.0.1"
    cfg=sherpa_onnx.VadModelConfig()
    cfg.silero_vad.model=str(model)
    cfg.sample_rate=16000
    cfg.num_threads=1
    cfg.provider="cpu"
    cfg.debug=False
    assert cfg.silero_vad.threshold==0.5
    assert cfg.silero_vad.min_silence_duration==0.5
    assert cfg.silero_vad.min_speech_duration==0.25
    assert cfg.silero_vad.window_size==512
    assert cfg.silero_vad.max_speech_duration==20
    t=time.perf_counter()
    vad=sherpa_onnx.VoiceActivityDetector(cfg,buffer_size_in_seconds=45)
    cold=round((time.perf_counter()-t)*1000,2)
    available=memory_floor(6)
    results=[]
    for row,data,rms,_ in items:
        adapter=VadObservation(vad,np,rms,len(data)//2,available)
        session=SpeechSession("vad_fixture_"+str(len(results)),adapter)
        assert session.start()==[]
        t=time.perf_counter()
        for pos in range(0,len(data),640):
            memory_floor(6)
            # Any error becomes an explicit noncommittable error; never count as pass.
            assert session.feed(data[pos:pos+640])==[]
        adapter.finalize_observation()
        # Pure VAD has no recognition text; explicitly close the research session
        # by cancellation after observation, rather than falsely emitting final.
        end=session.cancel()
        assert len(end)==1 and end[0].phase=="cancelled" and not end[0].committable
        available=min(available,adapter.min_available,memory_floor(6))
        results.append({**row,"segments":adapter.events,
                        "speech_transitions":adapter.transitions,
                        "stream_segments":sum(x["phase"]=="stream" for x in adapter.events),
                        "flush_segments":sum(x["phase"]=="explicit_flush" for x in adapter.events),
                        "session_terminal":end[0].phase,
                        "committable_events":0,
                        "processing_wall_ms":round((time.perf_counter()-t)*1000,2)})
    result={"sdk":"sherpa-onnx 2.0.1","model":"Silero VAD upstream v5.0",
            "model_size":MODEL_SIZE,"model_sha256":MODEL_SHA,"source":SOURCE,
            "configuration":{"threshold":0.5,"min_silence_duration":0.5,
                "min_speech_duration":0.25,"max_speech_duration":20,
                "window_size":512,"sample_rate":16000,"provider":"cpu","threads":1},
            "cold_ready_ms":cold,"start_available_gib":[round(start_a,2),round(start_b,2)],
            "min_running_available_gib":round(available,2),"results":results,
            "limitations":["no annotated speech boundary ground truth",
                          "RMS is a proxy not speech truth","no appended synthetic silence",
                          "original short remainder passed to SDK; flush separately recorded",
                          "file-order input without physical real-time pacing",
                          "no ASR or user final/commit generated"]}
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(json.dumps({"samples":len(results),"segments":sum(len(x["segments"]) for x in results),
                      "stream_segments":sum(x["stream_segments"] for x in results),
                      "flush_segments":sum(x["flush_segments"] for x in results),
                      "commits":0,"min_ram":result["min_running_available_gib"]}))


if __name__=="__main__":
    try:
        if len(sys.argv)!=4:raise ValueError("samples-root model-file output-json")
        main(*sys.argv[1:])
    except BaseException as error:
        print("RESEARCH_STOP",type(error).__name__,file=sys.stderr)
        raise SystemExit(1)
