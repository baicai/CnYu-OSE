"""Research-only WeNet CTC dynamic-chunk A/B, exact existing public PCM, no user input."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import wave

from runtime_memory import read_windows_memory
from verify_natural_overlap_voxlock import mem
from session import SpeechSession
import verify_local_engine as h

ROOT = Path(__file__).resolve().parents[2]
MODEL = Path(r'D:\models\CnYu-OSE\wenet-aishell2-streaming-int8-c2ed0a5')
OUT = ROOT / 'data/workspace/_tmp/wenet-chunk-ab-20261227'
SOURCE = Path(os.environ.get('CNYU_OSE_EXISTING_SAMPLES', r'D:\code\.webcodex-worktrees\tasks-candidate-resume-8d63f92c\Task\.local-test-tmp\asr-baseline-20261224'))
SHA = 'b5bfb4a559b3efa80ff973b55989d897b617ebc533e31ff5c05974fed0103a4d'
ARMS = ((16, 4), (4, 16))


def verify_artifact():
    p = MODEL / 'model-streaming.int8.onnx'
    assert p.stat().st_size == 49879334 and h.sha(p) == SHA
    b = (MODEL / 'tokens.txt').read_bytes()
    assert len(b) == 45912 and hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest() == '5478d9ad9ee70bc7e1f98a6f003b7f7260b9f1ef'
    # Top-level protobuf ModelProto metadata only; seek past the weight graph.
    def varint(f):
        n = 0
        for shift in range(0, 70, 7):
            b = f.read(1)
            if not b:
                raise EOFError
            n |= (b[0] & 127) << shift
            if b[0] < 128:
                return n
        raise ValueError('varint')
    entries = {}
    with p.open('rb') as f:
        end = p.stat().st_size
        while f.tell() < end:
            key = varint(f)
            field, wire = key >> 3, key & 7
            if wire == 0:
                varint(f)
            elif wire in (1, 5):
                f.seek(8 if wire == 1 else 4, 1)
            elif wire == 2:
                n = varint(f)
                assert f.tell() + n <= end
                if field != 14:
                    f.seek(n, 1)
                    continue
                assert n <= 65536
                child = io.BytesIO(f.read(n))
                entry = {}
                while child.tell() < n:
                    k = varint(child)
                    assert k & 7 == 2
                    size = varint(child)
                    assert child.tell() + size <= n
                    entry[k >> 3] = child.read(size).decode('utf8')
                entries[entry[1]] = entry[2]
            else:
                raise ValueError(wire)
    assert entries['model_type'] == 'wenet_ctc'
    assert (entries['chunk_size'], entries['left_chunks'], entries['subsampling_factor'], entries['right_context']) == ('16', '4', '4', '6')
    return entries


def memory(minimum):
    m = read_windows_memory()
    assert m.physical_gib >= minimum and m.commit_gib >= minimum, 'research memory gate'
    return [m.physical_gib, m.commit_gib]


def worker(chunk_size, left_chunks):
    import numpy as np
    import sherpa_onnx as sdk
    assert (chunk_size, left_chunks) in ARMS and sdk.__version__ == '2.0.1'
    md = verify_artifact()
    items = h.resident.fixture_payloads(SOURCE)
    metadata = {}
    for cohort in ('aishell-stratified-20261224', 'ascend-mixed-20261224'):
        rows = json.loads((SOURCE / cohort / 'samples.json').read_text('utf-8-sig'))
        metadata[cohort] = {x['row_idx']: x for x in rows}
    t = time.perf_counter()
    r = sdk.OnlineRecognizer.from_wenet_ctc(tokens=str(MODEL / 'tokens.txt'), model=str(MODEL / 'model-streaming.int8.onnx'), chunk_size=chunk_size, num_left_chunks=left_chunks, num_threads=2, sample_rate=16000, feature_dim=80, provider='cpu', decoding_method='greedy_search', enable_endpoint_detection=False, debug=False)
    cold_ms = (time.perf_counter() - t) * 1000

    class Adapter:
        def __init__(self):
            self.stream = None
            self.compute_ms = 0.0
            self.first_decode_chunk = None
            self.chunks = 0

        def start(self):
            self.stream = r.create_stream()

        def drain(self):
            n = 0
            while r.is_ready(self.stream):
                assert n < 64
                if self.first_decode_chunk is None:
                    self.first_decode_chunk = self.chunks
                t = time.perf_counter()
                r.decode_stream(self.stream)
                self.compute_ms += (time.perf_counter() - t) * 1000
                n += 1

        def chunk(self, b):
            self.chunks += 1
            self.stream.accept_waveform(16000, np.frombuffer(b, dtype='<i2').astype(np.float32) / 32768)
            self.drain()
            return r.get_result(self.stream)

        def finish(self):
            self.stream.input_finished()
            self.drain()
            return r.get_result(self.stream)

        def close(self):
            self.stream = None

    data = []
    for x in items:
        memory(6.01)
        blob = base64.b64decode(x['wavBase64'], validate=True)
        assert hashlib.sha256(blob).hexdigest() == x['sha256']
        with wave.open(io.BytesIO(blob), 'rb') as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getcomptype()) == (1, 2, 16000, 'NONE')
            pcm = w.readframes(w.getnframes())
        mixed = x['cohort'].startswith('ascend')
        units = h.normalize(metadata[x['cohort']][x['row']]['text'], mixed)
        adapter = Adapter()
        session = SpeechSession('public-' + str(x['row']), adapter)
        assert session.start() == []
        events = []
        t = time.perf_counter()
        for pos in range(0, len(pcm), 640):
            b = pcm[pos:pos + 640]
            time.sleep(max(0, t + (pos + len(b)) / 32000 - time.perf_counter()))
            events.extend((time.perf_counter(), e) for e in session.feed(b))
        finish = time.perf_counter()
        final = session.finish()
        end = time.perf_counter()
        assert len(final) == 1 and final[0].committable and final[0].phase == 'final' and not any(e.committable for _, e in events)
        out = h.normalize(final[0].text, mixed)
        partials = [(ms, h.normalize(e.text, mixed)) for ms, e in events if e.phase == 'partial']
        stable = next((ms for j, (ms, z) in enumerate(partials) if z and z == out[:len(z)] and all(q[:len(z)] == z for _, q in partials[j:])), None)
        data.append({'cohort': x['cohort'], 'row': x['row'], 'fixture_sha256': x['sha256'], 'units': len(units), 'edits': h.edit(units, out), 'first_decode_pcm_ms': adapter.first_decode_chunk * 20 if adapter.first_decode_chunk else None, 'first_nonempty_ms': (partials[0][0] - t) * 1000 if partials else None, 'first_stable_ms': (stable - t) * 1000 if stable else None, 'decode_compute_rtf': adapter.compute_ms / (len(pcm) / 32), 'finish_to_final_ms': (end - finish) * 1000, 'clip_end_to_final_ms': (end - t - len(pcm) / 32000) * 1000, 'partial_events': len(partials), 'finals': 1})
    (OUT / f'arm-{chunk_size}.json').write_text(json.dumps({'chunk_size':chunk_size, 'left_chunks':left_chunks, 'sdk':sdk.__version__, 'model_sha256':SHA, 'metadata':md, 'model_load_ms':cold_ms, 'results':data}, indent=2), encoding='utf8')


def main():
    assert all(x.drive.lower() == 'd:' for x in (ROOT, MODEL, SOURCE, OUT))
    verify_artifact()
    assert not OUT.exists()
    OUT.mkdir()
    base = Path.home() / '.octop-demo' / 'portable'
    env = os.environ.copy()
    env.update(PYTHONPATH=str(base / 'packages'), PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1', PYTHONNOUSERSITE='1', TEMP=str(OUT), TMP=str(OUT), HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2')
    result = []
    for chunk_size, left_chunks in ARMS:
        pre = [memory(9)]
        time.sleep(2)
        pre.append(memory(9))
        log = OUT / f'arm-{chunk_size}.stderr'
        with log.open('xb') as err:
            p = subprocess.Popen([str(base / 'runtime/python.exe'), '-B', __file__, '--worker', str(chunk_size), str(left_chunks)], cwd=OUT, env=env, stdout=subprocess.DEVNULL, stderr=err, creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            low = [min(m[i] for m in pre) for i in range(2)]
            peak = {}
            deadline = time.monotonic() + 130
            try:
                while p.poll() is None:
                    m = memory(6.01)
                    low = [min(a, b) for a, b in zip(low, m)]
                    for k, v in mem(p).items():
                        peak[k] = max(peak.get(k, 0), v)
                    if time.monotonic() > deadline:
                        raise RuntimeError('research worker timeout')
                    time.sleep(.2)
                assert p.returncode == 0, 'real worker failed'
            finally:
                if p.poll() is None:
                    p.terminate()
                    p.wait(timeout=5)
        arm = json.loads((OUT / f'arm-{chunk_size}.json').read_text('utf8'))
        arm.update(preflight_physical_commit_gib=pre, min_physical_commit_gib=low, resources=peak, stderr_bytes=log.stat().st_size, worker_exit=p.returncode)
        result.append(arm)
    assert [x['fixture_sha256'] for x in result[0]['results']] == [x['fixture_sha256'] for x in result[1]['results']]
    (OUT / 'result.json').write_text(json.dumps({'scope':'exact existing four public PCM, native same streaming weight default16/left4 vs chunk4/left16; no real microphone, no model or product default changes', 'arms': result}, indent=2), encoding='utf8')
    print(json.dumps(result, ensure_ascii=True))


if __name__ == '__main__':
    worker(int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) == 4 and sys.argv[1] == '--worker' else main()
