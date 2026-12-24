"""Research-only real target isolation from exact public AISHELL4 extracted frames.
Do not pass arbitrary file paths; the independent target reference and overlap are
frozen, fingerprinted original recording excerpts. No audio output is written.
"""
import ctypes,hashlib,json,os,subprocess,sys,time,wave,io,unicodedata,gc
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data'/'workspace'/'natural-overlap-20261225'
MODEL=Path(r'D:\models\CnYu-OSE\voxlock-1.1.1-sherpa2.0.1')
OLD=Path(os.environ.get('CNYU_OSE_EXISTING_SAMPLES',r'D:\code\.webcodex-worktrees\tasks-candidate-resume-8d63f92c\Task\.local-test-tmp\asr-baseline-20261224'))/'zipformer-98590b7'
def sha(b):return hashlib.sha256(b).hexdigest()
def fsha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def available():
    class MS(ctypes.Structure):
        _fields_=[('dwLength',ctypes.c_ulong),('dwMemoryLoad',ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ('ullTotalPhys','ullAvailPhys','ullTotalPageFile','ullAvailPageFile','ullTotalVirtual','ullAvailVirtual','ullAvailExtendedVirtual')]
    m=MS();m.dwLength=ctypes.sizeof(m);assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPhys/1024**3
def mem(p):
    class PMC(ctypes.Structure):
        _fields_=[('cb',ctypes.c_ulong),('PageFaultCount',ctypes.c_ulong)]+[(k,ctypes.c_size_t) for k in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage','PrivateUsage')]
    m=PMC();m.cb=ctypes.sizeof(m)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(int(p._handle)),ctypes.byref(m),m.cb):return {}
    return {'peak_ws_bytes':m.PeakWorkingSetSize,'peak_commit_bytes':m.PeakPagefileUsage}
def normalize(s):
    return [c for c in unicodedata.normalize('NFKC',s).casefold() if not c.isspace() and not unicodedata.category(c).startswith(('P','Z'))]
def edit(a,b):
    q=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        d=[i]
        for j,y in enumerate(b,1):d.append(min(q[j]+1,d[j-1]+1,q[j-1]+(x!=y)))
        q=d
    return q[-1]
def pcm(path,expected,frames):
    import numpy as np
    with wave.open(str(path),'rb') as w:
        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())==(1,2,16000,frames,'NONE')
        b=w.readframes(frames)
    assert sha(b)==expected
    return np.frombuffer(b,dtype='<i2').astype(np.float32)/32768.0

def worker():
    import numpy as np
    import sherpa_onnx as s
    assert s.__version__=='2.0.1'
    expected={'voxlock_enroll.onnx':(12476014,'5d06048c156bb8cd422d29848e6d38fb26a7b39f6f7fd92eccf2a6ed1ce003c6'),'voxlock_chunk_int8.onnx':(66608910,'df61a9d0062b0adbcf1182302b1eb8b815f15ac47ea4923e8e164c1aff64121d')}
    for n,(size,digest) in expected.items():assert (MODEL/n).stat().st_size==size and fsha(MODEL/n)==digest
    ref=pcm(D/'reference.wav','04453d1fcec75be2af28f6986e600fb3b6603e24b4e2b74d37485b6d8a8246fd',48000)
    x=pcm(D/'overlap.wav','af6dcf436480f794b21309df1fe5563acb9a9c1f58ac8c19fdaec5863be628ac',42636)
    assert np.isfinite(ref).all() and np.max(np.abs(ref))>0
    truth=json.loads((D/'private-local-reference.json').read_text('utf8'));target=normalize(truth['target']);intr=normalize(truth['interferer'])
    assert len(target)==9 and len(intr)==3
    v=s.OfflineSpeechDenoiserVoxLockModelConfig(enroll_model=str(MODEL/'voxlock_enroll.onnx'),chunk_model=str(MODEL/'voxlock_chunk_int8.onnx'),voice_sample=str(D/'reference.wav'))
    cfg=s.OnlineSpeechDenoiserConfig(model=s.OfflineSpeechDenoiserModelConfig(voxlock=v,num_threads=2,provider='cpu',debug=False))
    assert cfg.validate()
    t=time.perf_counter();den=s.OnlineSpeechDenoiser(cfg);cold=(time.perf_counter()-t)*1000
    assert den.sample_rate==16000
    outputs=[];first=None;compute=0.;start=time.perf_counter()
    for j in range(0,len(x),320):
        a=x[j:j+320];time.sleep(max(0,start+(j+len(a))/16000-time.perf_counter()))
        t=time.perf_counter();r=den.run(a,16000);compute+=(time.perf_counter()-t)*1000
        z=np.asarray(r.samples,dtype=np.float32)
        if len(z):
            assert r.sample_rate==16000
            if first is None:first=(time.perf_counter()-start)*1000
            outputs.append(z.copy())
    t=time.perf_counter();r=den.flush();flush=(time.perf_counter()-t)*1000
    if len(r.samples):
        assert r.sample_rate==16000
        outputs.append(np.asarray(r.samples,dtype=np.float32).copy())
    elapsed=(time.perf_counter()-start)*1000;y=np.concatenate(outputs)
    assert np.isfinite(y).all() and len(y)==len(x), (len(y),len(x))
    del den;gc.collect()
    assert available()>6
    manifest=json.loads((OLD/'official-manifest.json').read_text('utf-8-sig'))
    for z in manifest:
        p=OLD/z['name'];assert p.stat().st_size==z['size']
        if p.name=='tokens.txt':
            b=p.read_bytes();actual=hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()
        else:actual=fsha(p)
        assert actual==z['etag']
    t=time.perf_counter()
    r=s.OnlineRecognizer.from_transducer(tokens=str(OLD/'tokens.txt'),encoder=str(OLD/'encoder-epoch-99-avg-1.int8.onnx'),decoder=str(OLD/'decoder-epoch-99-avg-1.onnx'),joiner=str(OLD/'joiner-epoch-99-avg-1.int8.onnx'),num_threads=2,sample_rate=16000,feature_dim=80,provider='cpu',enable_endpoint_detection=False,decoding_method='greedy_search',debug=False)
    asr_cold=(time.perf_counter()-t)*1000
    def evaluate(a):
        stream=r.create_stream();t=time.perf_counter()
        events=[];last=''
        for j in range(0,len(a),320):
            chunk=a[j:j+320];time.sleep(max(0,t+(j+len(chunk))/16000-time.perf_counter()))
            stream.accept_waveform(16000,chunk)
            while r.is_ready(stream):r.decode_stream(stream)
            z=r.get_result(stream)
            if z and z!=last:
                events.append(((time.perf_counter()-t)*1000,normalize(z)));last=z
        finish=time.perf_counter();stream.input_finished()
        while r.is_ready(stream):r.decode_stream(stream)
        out=normalize(r.get_result(stream));elapsed=(time.perf_counter()-t)*1000
        firststable=next((ms for i,(ms,z) in enumerate(events) if z and z==out[:len(z)] and all(q[:len(z)]==z for _,q in events[i:])),None)
        exclusive=set(intr)-set(target)
        return {'output_units':len(out),'target_edits':edit(target,out),'target_units':len(target),'interferer_full_phrase_present':''.join(intr) in ''.join(out),'interferer_unique_chars_present_count':sum(c in out for c in exclusive),'interferer_unique_chars_reference_count':len(exclusive),'first_stable_ms':firststable,'first_nonempty_ms':events[0][0] if events else None,'finish_to_final_ms':(time.perf_counter()-finish)*1000,'clip_end_to_final_ms':elapsed-len(a)*1000/16000}
    baseline=evaluate(x);isolated=evaluate(y)
    result={'scope':'one fixed original natural simultaneous two-voice meeting excerpt, anonymous independent 3s same-target reference; offline local warm replay, no physical key, no waveform or transcript output','sdk':s.__version__,'model_version':'1.1.1','input_samples':len(x),'output_samples':len(y),'reference_samples':len(ref),'denoiser_cold_ms':cold,'denoiser_first_output_ms':first,'denoiser_run_compute_ms':compute,'denoiser_flush_ms':flush,'denoiser_total_wall_ms':elapsed,'asr_cold_ms':asr_cold,'original':baseline,'isolated':isolated,'denoiser_output_float32_pcm_sha256':sha(y.astype('<f4').tobytes()),'asr_after_separation_not_combined_realtime_pipeline':True}
    (D/'voxlock-result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result,ensure_ascii=True))

def main():
    assert D.drive.casefold()=='d:' and MODEL.drive.casefold()=='d:' and OLD.drive.casefold()=='d:'
    pre=[]
    for _ in range(3):
        value=available();assert value>=8;pre.append(value);time.sleep(2)
    base=Path.home()/'.octop-demo'/'portable'
    env=os.environ.copy();env.update(PYTHONPATH=str(base/'packages'),PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',TEMP=str(D),TMP=str(D),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
    out=D/'voxlock-result.json';assert not out.exists()
    log=D/'worker.stderr';assert not log.exists()
    with log.open('xb') as err:
        p=subprocess.Popen([str(base/'runtime'/'python.exe'),'-B',__file__,'--worker'],cwd=D,env=env,stdout=subprocess.PIPE,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        low=min(pre);peak={};deadline=time.monotonic()+120
        try:
            while p.poll() is None:
                a=available();low=min(low,a)
                for k,v in mem(p).items():peak[k]=max(peak.get(k,0),v)
                if a<6.01 or time.monotonic()>deadline:p.terminate();raise RuntimeError('resource guard stopped')
                time.sleep(.2)
            assert p.returncode==0, 'worker failed (inspect narrow stderr)'
        finally:
            if p.poll() is None:p.terminate();p.wait(timeout=5)
    stderr=log.read_text('utf8',errors='replace').casefold()
    assert not any(x in stderr for x in ('fall back','fallback','too short','failed to read','could not read','invalid voice sample','auto enroll','auto-enroll')), 'possible reference fallback'
    data=json.loads(out.read_text('utf8'));data.update(preflight_available_gib=pre,min_available_gib=low,resources=peak,monitor_interval_ms=200,hard_stop_gib=6.01,worker_exit=p.returncode,stderr_bytes=log.stat().st_size,reference_fallback_warning=False)
    out.write_text(json.dumps(data,indent=2),encoding='utf8');print(json.dumps(data,ensure_ascii=True))
if __name__=='__main__':worker() if len(sys.argv)==2 and sys.argv[1]=='--worker' else main()
