"""Real two-pass research session on the one frozen AISHELL-4 public excerpt.

No product/allowlist changes. Existing streaming worker closes before existing
standalone offline FunASR worker starts. Final is a full replacement, not fusion.
"""
import base64,hashlib,json,os,queue,subprocess,sys,threading,time,wave
from pathlib import Path
from session import SpeechSession
from verify_local_engine import Stream,normalize,edit,memory_floor

ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data'/'workspace'/'natural-meeting-20261225'
WAV_SHA='d970a80e4c46e4ffd014bb77b0c84f0c26fe3d10bb048b58e6b071804269e255'
PCM_SHA='46e3490825d73c29008b32c74c45451b633ca64ce1c89676e4cdb8a1793273d5'
sha=lambda b:hashlib.sha256(b).hexdigest()


def refiner(stream, blob, pcm, stats):
    def refine(request_id, received):
        assert request_id=='meeting-two-pass' and received==pcm and sha(received)==PCM_SHA
        # Explicitly sequential; no second simultaneously resident ASR model.
        stream.close(); assert stream.p is None
        stats['ram_before_refiner_gib']=round(memory_floor(8),2)
        native=ROOT/'data'/'workspace'/'funasr-native-20261224'
        env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',TEMP=str(D),TMP=str(D),NUMBA_CACHE_DIR=str(D),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2');env.pop('PYTHONPATH',None)
        t=time.perf_counter();p=subprocess.Popen([str(native/'venv'/'Scripts'/'python.exe'),'-B',str(ROOT/'source'/'benchmarks'/'benchmark-native-funasr.py'),'--worker',str(native/'model')],cwd=D,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf8',creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        q=queue.Queue()
        def read():
            for line in p.stdout:q.put(line)
            q.put(None)
        threading.Thread(target=read,daemon=True).start()
        def next_row(timeout):
            end=time.monotonic()+timeout
            while time.monotonic()<end:
                memory_floor(6.01)
                try:line=q.get(timeout=.2)
                except queue.Empty:continue
                if line is None or len(line)>65536:raise RuntimeError('invalid worker response')
                return json.loads(line)
            raise TimeoutError('bounded worker timeout')
        try:
            ready=next_row(45);assert ready['ready'] is True
            stats['refiner_cold_ready_ms']=round((time.perf_counter()-t)*1000,2)
            t_send=time.perf_counter();p.stdin.write(json.dumps({'wavBase64':base64.b64encode(blob).decode()})+'\n');p.stdin.flush();p.stdin.close()
            resp=next_row(45);assert isinstance(resp.get('text'),str) and resp['text'].strip()
            stats['refiner_ready_to_response_ms']=round((time.perf_counter()-t_send)*1000,2)
            stats['refiner_cpu_ms']=resp.get('cpu_ms');stats['refiner_peak_ws_bytes']=resp.get('peak_ws');stats['refiner_peak_commit_bytes']=resp.get('peak_commit')
            p.wait(timeout=5);assert p.returncode==0
            stats['refiner_total_ms']=round((time.perf_counter()-t)*1000,2)
            return resp['text']
        finally:
            if p.poll() is None:p.terminate();p.wait(timeout=5)
    return refine


def main():
    assert os.name=='nt' and D.drive.casefold()=='d:' and D.is_dir()
    blob=(D/'original-channel0-excerpt.wav').read_bytes();assert sha(blob)==WAV_SHA
    with wave.open(str(D/'original-channel0-excerpt.wav'),'rb') as w:
        assert (w.getnchannels(),w.getframerate(),w.getsampwidth())==(1,16000,2);pcm=w.readframes(w.getnframes())
    assert sha(pcm)==PCM_SHA
    refs=json.loads((D/'private-local-reference.json').read_text('utf8'));truth=normalize(''.join(refs),False);assert len(truth)==54
    initial=memory_floor(8);time.sleep(2);memory_floor(8)
    model=Path(os.environ.get('CNYU_OSE_ZIPFORMER_MODEL_DIR',r'D:\code\.webcodex-worktrees\tasks-candidate-resume-8d63f92c\Task\.local-test-tmp\asr-baseline-20261224\zipformer-98590b7'))
    stats={'wav_sha256':WAV_SHA,'pcm_sha256':PCM_SHA,'seconds':len(pcm)/32000,'ram_start_gib':round(initial,2),'method':'sequential actual stream then whole-utterance replacement; no model fusion'}
    stream=None;session=None;events=[]
    try:
        stream=Stream(model,D);stats['stream_cold_ready_ms']=round(stream.cold,2);memory_floor(6.01)
        session=SpeechSession('meeting-two-pass',stream,refiner(stream,blob,pcm,stats));assert session.start()==[]
        start=time.perf_counter()
        def record(e):events.append((time.perf_counter(),e))
        for j in range(0,len(pcm),640):
            if j%32000==0:memory_floor(6.01)
            chunk=pcm[j:j+640];time.sleep(max(0,start+(j+len(chunk))/32000-time.perf_counter()))
            for e in session.feed(chunk):record(e)
            assert session.state=='active' and not any(e.committable for _,e in events)
        finish_start=time.perf_counter();stats['finish_signal_after_planned_end_ms']=round((finish_start-start-len(pcm)/32000)*1000,2)
        for e in session.finish(record):record(e)
        xs=[x for _,x in events];assert [x.sequence for x in xs]==list(range(1,len(xs)+1));assert len(xs)>2
        assert xs[-2].phase=='draft' and xs[-2].source=='stream' and not xs[-2].committable
        assert xs[-1].phase=='final' and xs[-1].source=='refiner' and xs[-1].replaces==xs[-2].sequence
        assert sum(x.committable for x in xs)==1 and session.buffer==b'' and session.state=='final'
        partials=[(t,e) for t,e in events if e.phase=='partial'];assert partials
        seq=[e for _,e in partials]+xs[-2:];assert [x.replaces for x in seq]==[None]+[x.sequence for x in seq[:-1]]
        draft=normalize(xs[-2].text,False);final=normalize(xs[-1].text,False)
        stable=next((t for i,(t,e) in enumerate(partials) if normalize(e.text,False) and draft[:len(normalize(e.text,False))]==normalize(e.text,False) and all(normalize(z.text,False)[:len(normalize(e.text,False))]==normalize(e.text,False) for _,z in partials[i:])),None)
        stats.update(reference_units=len(truth),draft_edits=edit(truth,draft),final_edits=edit(truth,final),draft_units=len(draft),final_units=len(final),partial_events=len(partials),first_nonempty_partial_ms=round((partials[0][0]-start)*1000,2),first_stable_partial_ms=round((stable-start)*1000,2) if stable else None,draft_after_finish_signal_ms=round((events[-2][0]-finish_start)*1000,2),final_after_finish_signal_ms=round((events[-1][0]-finish_start)*1000,2),end_to_end_first_input_to_final_ms=round((events[-1][0]-start)*1000,2),terminal_count=1,committable_count=1,draft_final_exact_replacement=True,stream_reclaimed_before_refiner=True,buffer_cleared=True)
        (D/'two-pass.json').write_text(json.dumps(stats,indent=2),encoding='utf8');print(json.dumps(stats,ensure_ascii=True))
    finally:
        if session and session.state in ('new','active','finishing'):session.cancel()
        if stream:stream.close()

if __name__=='__main__':main()
