"""Research-only natural endpoint/segment validation using the pinned Sherpa SDK.

Run separately for each explicit profile (default / research05); each process
loads one model only and exits. No generated silence, no audio or transcript
output. Fixed public manifest and model hashes are mandatory. Not a product
default or calibrated VAD/physical button acceptance.
"""
import array
import ctypes
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
import unicodedata
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = (ROOT / "data" / "workspace").resolve()
COHORTS = {"aishell-stratified-20261224": (1, 2, 6),
           "ascend-mixed-20261224": (0, 3)}
PROFILES = {"default": 1.2, "research05": 0.5}


def require_d(p):
    p = Path(p).resolve()
    if os.name != "nt" or p.drive.casefold() != "d:":
        raise RuntimeError("D-drive research assets required")
    return p


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def memory_floor(minimum):
    class Status(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [
            (k, ctypes.c_ulonglong) for k in (
                "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile",
                "ullAvailPageFile", "ullTotalVirtual", "ullAvailVirtual",
                "ullAvailExtendedVirtual")]
    s = Status()
    s.dwLength = ctypes.sizeof(s)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
        raise RuntimeError("RAM query failed")
    available = s.ullAvailPhys / 1024**3
    if available < minimum:
        raise RuntimeError("RAM protection stopped research")
    return available


def rms_stats(data):
    samples = array.array("h", data)
    assert sys.byteorder == "little"
    values = [math.sqrt(sum(x*x for x in samples[i:i+320]) /
                        len(samples[i:i+320]))
              for i in range(0, len(samples), 320)]
    def quiet(level):
        count = longest = 0
        for value in values:
            count = count+1 if value < level else 0
            longest = max(longest, count)
        return [count*20, longest*20]
    return values, {str(level): quiet(level) for level in (200, 300, 500)}


def normalized(s, mixed):
    s = unicodedata.normalize("NFKC", s).casefold()
    if mixed:
        return re.findall(r"[\u3400-\u9fff]|[a-z]+(?:'[a-z]+)?|[0-9]+", s.replace("\u2019", "'"))
    return [c for c in s if not c.isspace()
            and not unicodedata.category(c).startswith(("P", "Z"))]


def edit(a, b):
    d = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(d[j]+1, row[j-1]+1, d[j-1]+(x != y)))
        d = row
    return d[-1]


def verified_inputs(root, include_all=False):
    all_stats = []
    chosen = []
    for cohort, indices in COHORTS.items():
        evidence = json.loads((ROOT / "doc/evidence" /
                               (cohort+"-sample-hashes.json")).read_text(encoding="utf8"))
        directory = require_d(root / cohort)
        manifest = directory / "samples.json"
        assert digest(manifest) == evidence["source_manifest_sha256"]
        rows = json.loads(manifest.read_text(encoding="utf-8-sig"))
        lookup = {x["public_row_index"]: x["audio_sha256"] for x in evidence["samples"]}
        assert {x["row_idx"]: x["sha256"] for x in rows} == lookup
        for i, item in enumerate(rows):
            p = require_d(directory / item["file"])
            assert p.is_relative_to(directory) and digest(p) == lookup[item["row_idx"]]
            with wave.open(str(p), "rb") as w:
                assert (w.getnchannels(), w.getsampwidth(), w.getframerate(),
                        w.getcomptype()) == (1, 2, 16000, "NONE")
                data = w.readframes(w.getnframes())
            rms, stats = rms_stats(data)
            row = {"cohort": cohort.split("-")[0], "index": i,
                   "audio_sha256": item["sha256"], "duration_ms": round(len(data)/32),
                   "quiet_tail_and_longest_ms": stats}
            all_stats.append(row)
            if include_all or i in indices:
                chosen.append((row, data, rms, item["text"]))
    assert len(all_stats) == 20 and len(chosen) == (20 if include_all else 5)
    return all_stats, chosen


def verify_model(root):
    model = require_d(root/"zipformer-98590b7")
    m = json.loads((model/"official-manifest.json").read_text(encoding="utf-8-sig"))
    assert len(m) == 4
    verified = {}
    for x in m:
        p = model/x["name"]
        assert p.resolve().is_relative_to(model) and p.stat().st_size == x["size"]
        if p.name == "tokens.txt":
            b = p.read_bytes()
            check = hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
        else:
            check = digest(p)
        assert check == x["etag"]
        verified[p.name] = digest(p)
    return model, verified


def main(samples_arg, output_arg, profile):
    root = require_d(samples_arg)
    out = require_d(output_arg)
    assert out.is_relative_to(WORK) and out.parent.is_dir() and not out.exists()
    if profile not in PROFILES:
        raise ValueError("explicit SDK research profile required")
    first = memory_floor(8)
    time.sleep(5)
    second = memory_floor(8)
    all_stats, chosen = verified_inputs(root)
    model, model_hash = verify_model(root)
    memory_floor(8)
    import numpy as np
    import sherpa_onnx
    assert sherpa_onnx.__version__ == "2.0.1"
    t = time.perf_counter()
    r = sherpa_onnx.OnlineRecognizer.from_transducer(
        tokens=str(model/'tokens.txt'),
        encoder=str(model/'encoder-epoch-99-avg-1.int8.onnx'),
        decoder=str(model/'decoder-epoch-99-avg-1.onnx'),
        joiner=str(model/'joiner-epoch-99-avg-1.int8.onnx'),
        num_threads=2, sample_rate=16000, feature_dim=80, provider='cpu',
        enable_endpoint_detection=True, rule1_min_trailing_silence=2.4,
        rule2_min_trailing_silence=PROFILES[profile],
        rule3_min_utterance_length=20.0,
        decoding_method='greedy_search', debug=False)
    cold = round((time.perf_counter()-t)*1000, 2)
    min_avail = memory_floor(6)
    def drain(s):
        nonlocal min_avail
        count = 0
        while r.is_ready(s):
            min_avail = min(min_avail, memory_floor(6))
            r.decode_stream(s)
            count += 1
            if count > 500:
                raise RuntimeError("decoder bound exceeded")
    results = []
    for row, data, rms, ref in chosen:
        s = r.create_stream()
        texts = []
        events = []
        start = time.perf_counter()
        for pos in range(0, len(data), 640):
            min_avail = min(min_avail, memory_floor(6))
            block = data[pos:pos+640]
            s.accept_waveform(16000, np.frombuffer(block, dtype='<i2').astype(np.float32)/32768.0)
            drain(s)
            if r.is_endpoint(s):
                text = r.get_result(s)
                consumed = round((pos+len(block))/32)
                remaining = rms[(pos+len(block)+639)//640:]
                active = sum(x >= 300 for x in remaining)*20
                events.append({"input_ms":consumed,
                               "remaining_ms":max(0,row["duration_ms"]-consumed),
                               "later_above_rms300_proxy_ms":active,
                               "decoded_segment_units":len(normalized(text,row["cohort"]=="ascend"))})
                texts.append(text)
                r.reset(s)
        s.input_finished()
        drain(s)
        text = r.get_result(s)
        after_finish = bool(r.is_endpoint(s))
        if text:
            texts.append(text)
        a = normalized(ref, row["cohort"]=="ascend")
        b = normalized(" ".join(texts), row["cohort"]=="ascend")
        # Store only counts and timing; never emit model text or reference strings.
        results.append({**row, "sdk_endpoints_before_finish":events,
                        "sdk_endpoint_after_explicit_finish":after_finish,
                        "final_segment_units":len(normalized(text,row["cohort"]=="ascend")),
                        "reference_units":len(a),"edit_errors":edit(a,b),
                        "emitted_segments":len([x for x in texts if x]),
                        "processing_wall_ms":round((time.perf_counter()-start)*1000,2)})
        del s, texts, text, ref, a, b
    min_avail = min(min_avail, memory_floor(6))
    result={"sdk":"sherpa-onnx 2.0.1","profile":profile,
            "rule1":2.4,"rule2":PROFILES[profile],"rule3":20.0,
            "cold_ready_ms":cold,"start_available_gib":[round(first,2),round(second,2)],
            "min_running_available_gib":round(min_avail,2),
            "model_sha256":model_hash,"natural_quiet_proxy_all_20":all_stats,"results":results,
            "limitations":["20ms RMS proxy is not VAD truth","no appended silence",
                           "audio fed in file order without physical real-time pacing",
                           "no hardware or product acceptance","research profile not a recommended default"]}
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(json.dumps({"profile":profile,"samples":len(results),
                      "before_finish_endpoints":sum(len(x['sdk_endpoints_before_finish']) for x in results),
                      "min_ram":result["min_running_available_gib"]}))


if __name__ == "__main__":
    try:
        if len(sys.argv)!=4:
            raise ValueError("samples-root output-json profile")
        main(*sys.argv[1:])
    except BaseException as error:
        # Keep raw SDK errors/path/content out of shared logs.
        print("RESEARCH_STOP",type(error).__name__,file=sys.stderr)
        raise SystemExit(1)
