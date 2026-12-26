"""Calibrated non-music synthetic environment noise + exact existing native DPDFNet.
No physical capture, private sound, audio files or transcript output. Research only.
"""
import gc,hashlib,json,os,subprocess,sys,time
from pathlib import Path
from verify_natural_meeting_dpdfnet import ROOT,MODEL,OLD,SHA
from verify_natural_overlap_voxlock import available,mem
import verify_local_engine as h
from verify_natural_endpoint import verified_inputs,verify_model,require_d
from input_window import SAMPLES
from session import SpeechSession

SEED=20261226

def worker(out,enhance_only=False):
    import numpy as np
    import sherpa_onnx as s
    assert s.__version__=="2.0.1" and MODEL.stat().st_size==8791035 and h.sha(MODEL)==SHA
    _,items=verified_inputs(SAMPLES,include_all=True)
    row,pcm,_,ref=next(x for x in items if x[0]["cohort"]=="aishell" and x[0]["index"]==2)
    truth=h.normalize(ref,False)
    clean=np.frombuffer(pcm,dtype="<i2").astype(np.float64)/32768
    rng=np.random.default_rng(SEED)
    # Synthetic non-musical broad-band air/room-like noise: reproducible
    # white and short moving-average colored components. Not a real room.
    white=rng.standard_normal(len(clean)+63)
    colored=np.convolve(white,np.ones(64)/64,mode="valid")
    noise=.35*white[63:]+.65*colored/np.std(colored)
    noise-=noise.mean()
    def power(a):return float(np.mean(np.square(a,dtype=np.float64)))
    def db(x):return float(10*np.log10(max(x,1e-30)))
    def quant(a):
        clip=int(np.count_nonzero((a<-1)|(a>32767/32768)))
        b=np.clip(np.rint(a*32768),-32768,32767).astype("<i2")
        return b,b.astype(np.float64)/32768,clip
    def metrics(target,observed):
        assert len(target)==len(observed) and len(target)>0
        gain=float(np.dot(observed,target)/np.dot(target,target))
        projection=gain*target
        return {"snr_db":db(power(target)/max(power(observed-target),1e-30)),
                "si_sdr_db":db(power(projection)/max(power(observed-projection),1e-30)),
                "projection_gain":gain,"rms_gain_db":db(power(observed)/max(power(target),1e-30)),
                "peak":float(np.max(np.abs(observed)))}

    cases=[];fixed_lag=None
    result={"asr_requested":not enhance_only,"scope":"Frozen public AISHELL idx2 with deterministic synthetic non-musical additive noise; calibrated full-clip SNR, original clean reference; existing DPDFNet streaming SDK; optional same original Zipformer research stream, no physical device/audio/transcript persisted",
            "model_sha256":SHA,"sdk":s.__version__,"fixture_sha256":row["audio_sha256"],"seed":SEED,
            "numpy":np.__version__,"sample_rate":16000,"frame_samples":320,"cases":[],"asr_complete":False}
    def save():out.write_text(json.dumps(result,indent=2),encoding="utf8")
    for snr in (None,10,0):
        h.memory_floor(6.01)
        n=np.zeros_like(clean) if snr is None else noise*np.sqrt(power(clean)/power(noise)/(10**(snr/10)))
        peak=float(np.max(np.abs(clean+n)))
        scale=min(1.,.95/max(peak,1e-30))
        target=clean*scale
        raw_pcm,raw,raw_clip=quant((clean+n)*scale)
        assert not raw_clip and len(raw)==len(clean)
        cfg=s.OnlineSpeechDenoiserConfig(model=s.OfflineSpeechDenoiserModelConfig(
            dpdfnet=s.OfflineSpeechDenoiserDpdfNetModelConfig(model=str(MODEL),attenuation_limit_db=0.0),
            num_threads=2,provider="cpu",debug=False))
        assert cfg.validate()
        t=time.perf_counter();den=s.OnlineSpeechDenoiser(cfg);cold=(time.perf_counter()-t)*1000
        assert den.sample_rate==16000 and den.frame_shift_in_samples==160
        chunks=[];times=[];start=time.perf_counter();first=None
        for offset in range(0,len(raw_pcm),320):
            if offset%16000==0:h.memory_floor(6.01)
            frame=raw_pcm[offset:offset+320].astype(np.float32)/32768
            time.sleep(max(0,start+(offset+len(frame))/16000-time.perf_counter()))
            t=time.perf_counter();z=den.run(frame,16000);times.append((time.perf_counter()-t)*1000)
            a=np.asarray(z.samples,dtype=np.float64)
            if len(a):
                assert z.sample_rate==16000 and np.isfinite(a).all()
                if first is None:first={"input_pcm_samples":offset+len(frame),"wall_ms":(time.perf_counter()-start)*1000}
                chunks.append(a.copy())
        t=time.perf_counter();z=den.flush();flush=(time.perf_counter()-t)*1000
        if len(z.samples):
            assert z.sample_rate==16000 and np.isfinite(z.samples).all()
            chunks.append(np.asarray(z.samples,dtype=np.float64).copy())
        enhanced=np.concatenate(chunks)
        assert len(enhanced)==len(raw)==len(target)
        end=time.perf_counter()
        enh_pcm,enh,clip=quant(enhanced)
        # Keep metric on original sample clock, no alignment cherry-picking.
        # Cross-correlation lag only as independent diagnostic (±160 samples).
        lag_scores=[]
        for lag in range(-160,161):
            x=enh[max(lag,0):len(enh)+min(lag,0)]
            y=target[max(-lag,0):len(target)-max(lag,0)]
            lag_scores.append(float(np.dot(x,y)/max(np.sqrt(np.dot(x,x)*np.dot(y,y)),1e-30)))
        own_lag=int(np.argmax(lag_scores))-160
        if snr is None:
            fixed_lag=own_lag
            result["fixed_alignment_from_clean_samples"]=fixed_lag
            result["alignment_policy"]="same clean-control lag for all cases; retain original-clock metrics and compare identical overlap"
        assert fixed_lag is not None
        raw_metrics=metrics(target,raw);enh_metrics=metrics(target,enh)
        # Derive the alignment solely from the unmodified clean control.
        # Score raw and enhanced against exactly the same clean overlap.
        lo=max(-fixed_lag,0);hi=len(target)-max(fixed_lag,0)
        overlap=target[lo:hi]
        raw_aligned=metrics(overlap,raw[lo:hi])
        enhanced_aligned=metrics(overlap,enh[lo+fixed_lag:hi+fixed_lag])
        clean_input_exact=snr is None and np.array_equal(raw[lo:hi],overlap)
        rec={"target_snr_db":snr,"scale":scale,"input_samples":len(raw),"output_samples":len(enh),
             "input_metrics":raw_metrics,"output_metrics":enh_metrics,
             "snr_improvement_db":enh_metrics["snr_db"]-raw_metrics["snr_db"],
             "si_sdr_improvement_db":enh_metrics["si_sdr_db"]-raw_metrics["si_sdr_db"],
             "raw_clipped_samples":raw_clip,"enhanced_saturated_samples":clip,
             "cross_correlation_lag_samples":own_lag,"alignment_overlap_samples":len(overlap),
             "aligned_input_metrics":raw_aligned,"aligned_output_metrics":enhanced_aligned,
             "aligned_clean_input_exact":bool(clean_input_exact),
             "aligned_snr_improvement_db":None if clean_input_exact else enhanced_aligned["snr_db"]-raw_aligned["snr_db"],
             "aligned_si_sdr_improvement_db":None if clean_input_exact else enhanced_aligned["si_sdr_db"]-raw_aligned["si_sdr_db"],
             "cold_ms":cold,"first_output":first,"compute_ms":sum(times),"flush_ms":flush,
             "chunk_compute_p95_ms":float(np.percentile(times,95)),"wall_ms":(end-start)*1000}
        result["cases"].append(rec);cases.append((raw_pcm.tobytes(),enh_pcm.tobytes(),rec))
        del den,enhanced,chunks;gc.collect();save()
        print(json.dumps({"enhancement":rec}),flush=True)
    result["enhancement_complete"]=True;save()
    if enhance_only:result["asr_blocked"]="enhancement-only repeat for corrected alignment; ASR preflight not retried";save();return
    try:result["asr_preflight_gib"]=h.memory_floor(10)
    except RuntimeError as e:result["asr_blocked"]=str(e);save();return
    verify_model(SAMPLES)
    t=time.perf_counter()
    recog=s.OnlineRecognizer.from_transducer(tokens=str(OLD/"tokens.txt"),encoder=str(OLD/"encoder-epoch-99-avg-1.int8.onnx"),
      decoder=str(OLD/"decoder-epoch-99-avg-1.onnx"),joiner=str(OLD/"joiner-epoch-99-avg-1.int8.onnx"),
      num_threads=2,sample_rate=16000,feature_dim=80,provider="cpu",enable_endpoint_detection=False,decoding_method="greedy_search",debug=False)
    result["asr_cold_ms"]=(time.perf_counter()-t)*1000
    class Stream:
        def start(self):self.stream=recog.create_stream()
        def drain(self):
            count=0
            while recog.is_ready(self.stream):
                recog.decode_stream(self.stream);count+=1;assert count<500
            return recog.get_result(self.stream)
        def chunk(self,buf):
            self.stream.accept_waveform(16000,np.frombuffer(buf,dtype="<i2").astype(np.float32)/32768)
            return self.drain()
        def finish(self):self.stream.input_finished();return self.drain()
        def close(self):self.stream=None
    def replay(buf,rid):
        sess=SpeechSession(rid,Stream());assert sess.start()==[]
        events=[];start=time.perf_counter()
        for j in range(0,len(buf),640):
            frame=buf[j:j+640]
            if j%32000==0:h.memory_floor(6.01)
            time.sleep(max(0,start+(j+len(frame))/32000-time.perf_counter()))
            for e in sess.feed(frame):assert e.phase!="error";events.append((time.perf_counter(),e))
        t=time.perf_counter();term=sess.finish();end=time.perf_counter()
        assert len(term)==1 and term[0].committable and len(truth)>0
        text=h.normalize(term[0].text,False)
        partials=[(at,h.normalize(e.text,False)) for at,e in events if e.phase=="partial"]
        stable=next((at for k,(at,z) in enumerate(partials) if z and z==text[:len(z)] and all(q[:len(z)]==z for _,q in partials[k:])),None)
        sess.stream.close()
        return {"reference_units":len(truth),"edits":h.edit(truth,text),"partial_events":len(partials),
                "first_stable_ms":(stable-start)*1000 if stable else None,
                "finish_to_final_ms":(end-t)*1000,"clip_end_to_final_ms":(end-start-len(buf)/32000)*1000,
                "final_count":1}
    for i,(raw,enh,rec) in enumerate(cases):
        # One recognizer stays initialized; independent fresh utterance streams.
        # The initial full ASR startup gate above was >=10 GiB.
        h.memory_floor(6.01)
        rec["raw_asr"]=replay(raw,f"raw-{i}");save()
        rec["enhanced_asr"]=replay(enh,f"enhanced-{i}");save()
        print(json.dumps({"asr":rec}),flush=True)
    del recog;gc.collect()
    result["asr_complete"]=True;save()

def main(out,enhance_only=False):
    out=require_d(out);assert out.is_relative_to(ROOT/"data/workspace") and not out.exists()
    first=h.memory_floor(8) # small denoiser only; ASR separately requires >=10
    base=Path.home()/".octop-demo"/"portable"
    env=os.environ.copy();env.update(PYTHONPATH=str(base/"packages"),PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1",
        PYTHONNOUSERSITE="1",OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2",MKL_NUM_THREADS="2",
        HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
    p=subprocess.Popen([str(base/"runtime"/"python.exe"),"-B",__file__,"--worker",str(out)]+(["--enhance-only"] if enhance_only else []),
        cwd=out.parent,env=env,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    low=first;peak={};deadline=time.monotonic()+100
    try:
        while p.poll() is None:
            a=available();low=min(low,a)
            for k,v in mem(p).items():peak[k]=max(peak.get(k,0),v)
            if a<6.01 or time.monotonic()>deadline:
                p.terminate();p.wait(timeout=5);break
            time.sleep(.2)
    finally:
        if p.poll() is None:p.terminate();p.wait(timeout=5)
    if out.exists():
        result=json.loads(out.read_text("utf8"));result.update(preflight_gib=first,min_gib=low,peak=peak,worker_exit=p.returncode,guard_hard_stop_gib=6.01)
        out.write_text(json.dumps(result,indent=2),encoding="utf8")
    assert p.returncode==0
if __name__=="__main__":
    if len(sys.argv) in (3,4) and sys.argv[1]=="--worker":worker(Path(sys.argv[2]),"--enhance-only" in sys.argv)
    elif len(sys.argv) in (2,3):main(Path(sys.argv[1]),"--enhance-only" in sys.argv)
    else:raise SystemExit("D workspace evidence path required")
