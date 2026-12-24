"""One actual streaming DPDFNet baseline -> original Zipformer vs raw input.
Fixed original public meeting only. Enhanced waveform remains transient memory.
Use existing SpeechSession for partial/final events; no product changes.
"""
import ctypes,hashlib,json,os,subprocess,sys,time,wave,gc
from pathlib import Path
from verify_natural_overlap_voxlock import available,mem,normalize,edit,fsha

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'data'/'workspace'/'natural-meeting-20261225'
D=ROOT/'data'/'workspace'/'natural-meeting-dpdfnet-20261225'
MODEL=Path(r'D:\models\CnYu-OSE\dpdfnet-baseline-374787734\dpdfnet_baseline.onnx')
OLD=Path(os.environ.get('CNYU_OSE_EXISTING_SAMPLES',r'D:\code\.webcodex-worktrees\tasks-candidate-resume-8d63f92c\Task\.local-test-tmp\asr-baseline-20261224'))/'zipformer-98590b7'
SHA='debaf0e8893479fca91b8b4c1eae8db195aa8980ccc9012f5809fde2b738151a'

def worker():
    import numpy as np
    import sherpa_onnx as s
    from session import SpeechSession
    import unicodedata
    # Match original verification's character normalization, not mixed-word score.
    def norm(x):return [c for c in unicodedata.normalize('NFKC',x).casefold() if not c.isspace() and not unicodedata.category(c).startswith(('P','Z'))]
    assert s.__version__=='2.0.1' and MODEL.stat().st_size==8791035 and fsha(MODEL)==SHA
    wav=SOURCE/'original-channel0-excerpt.wav'
    assert fsha(wav)=='d970a80e4c46e4ffd014bb77b0c84f0c26fe3d10bb048b58e6b071804269e255'
    with wave.open(str(wav),'rb') as w:
        assert (w.getnchannels(),w.getframerate(),w.getsampwidth(),w.getcomptype())==(1,16000,2,'NONE')
        pcm=w.readframes(w.getnframes())
    assert hashlib.sha256(pcm).hexdigest()=='46e3490825d73c29008b32c74c45451b633ca64ce1c89676e4cdb8a1793273d5'
    truth=norm(''.join(json.loads((SOURCE/'private-local-reference.json').read_text('utf8'))))
    assert len(truth)==54
    for x in json.loads((OLD/'official-manifest.json').read_text('utf-8-sig')):
        p=OLD/x['name'];assert p.stat().st_size==x['size']
        if p.name=='tokens.txt':
            b=p.read_bytes();actual=hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()
        else:actual=fsha(p)
        assert actual==x['etag']
    t=time.perf_counter()
    recog=s.OnlineRecognizer.from_transducer(tokens=str(OLD/'tokens.txt'),encoder=str(OLD/'encoder-epoch-99-avg-1.int8.onnx'),decoder=str(OLD/'decoder-epoch-99-avg-1.onnx'),joiner=str(OLD/'joiner-epoch-99-avg-1.int8.onnx'),num_threads=2,sample_rate=16000,feature_dim=80,provider='cpu',enable_endpoint_detection=False,decoding_method='greedy_search',debug=False)
    asr_cold=(time.perf_counter()-t)*1000

    class Pipeline:
        def __init__(self,den=None):
            self.den=den;self.stream=None;self.asr_compute=0.;self.den_compute=0.;self.flush_compute=0.
            self.input_samples=0;self.output_samples=0;self.first_output_ms=None;self.start_time=None
        def start(self):self.stream=recog.create_stream()
        def _asr(self,a):
            if len(a)==0:return
            assert np.isfinite(a).all()
            self.output_samples+=len(a)
            if self.first_output_ms is None:self.first_output_ms=(time.perf_counter()-self.start_time)*1000
            t=time.perf_counter();self.stream.accept_waveform(16000,a)
            count=0
            while recog.is_ready(self.stream):
                recog.decode_stream(self.stream);count+=1;assert count<500
            self.asr_compute+=(time.perf_counter()-t)*1000
        def chunk(self,buf):
            a=np.frombuffer(buf,dtype='<i2').astype(np.float32)/32768.0
            self.input_samples+=len(a)
            if self.den:
                t=time.perf_counter();z=self.den.run(a,16000);self.den_compute+=(time.perf_counter()-t)*1000
                a=np.asarray(z.samples,dtype=np.float32)
                if len(a):assert z.sample_rate==16000
            self._asr(a)
            return recog.get_result(self.stream)
        def finish(self):
            if self.den:
                t=time.perf_counter();z=self.den.flush();self.flush_compute=(time.perf_counter()-t)*1000
                a=np.asarray(z.samples,dtype=np.float32)
                if len(a):assert z.sample_rate==16000
                self._asr(a)
            assert self.input_samples==self.output_samples,(self.input_samples,self.output_samples)
            t=time.perf_counter();self.stream.input_finished()
            while recog.is_ready(self.stream):recog.decode_stream(self.stream)
            self.asr_compute+=(time.perf_counter()-t)*1000
            return recog.get_result(self.stream)
        def close(self):self.stream=None;self.den=None
    def replay(p,request):
        sess=SpeechSession(request,p)
        assert sess.start()==[]
        events=[];start=time.perf_counter();p.start_time=start
        for j in range(0,len(pcm),640):
            c=pcm[j:j+640];time.sleep(max(0,start+(j+len(c))/32000-time.perf_counter()))
            for e in sess.feed(c):events.append((time.perf_counter(),e));assert e.phase!='error'
        finish=time.perf_counter()
        terminal=sess.finish();end=time.perf_counter()
        assert len(terminal)==1 and terminal[0].committable and terminal[0].phase=='final'
        assert sess.state=='final' and sum(e.committable for _,e in events)==0
        text=norm(terminal[0].text)
        partials=[(t,norm(e.text)) for t,e in events if e.phase=='partial']
        stable=next((t for i,(t,z) in enumerate(partials) if z and z==text[:len(z)] and all(q[:len(z)]==z for _,q in partials[i:])),None)
        return {'reference_units':len(truth),'edit_errors':edit(truth,text),'output_units':len(text),'partial_events':len(partials),'first_nonempty_ms':(partials[0][0]-start)*1000 if partials else None,'first_stable_ms':(stable-start)*1000 if stable is not None else None,'finish_to_final_ms':(end-finish)*1000,'clip_end_to_final_ms':(end-start-len(pcm)/32000)*1000,'total_wall_ms':(end-start)*1000,'asr_compute_ms':p.asr_compute,'denoiser_compute_ms':p.den_compute,'denoiser_flush_ms':p.flush_compute,'first_input_to_asr_audio_ms':p.first_output_ms,'input_samples':p.input_samples,'asr_input_samples':p.output_samples,'committable_final_count':1}
    raw=replay(Pipeline(),'raw');gc.collect()
    assert available()>=8
    cfg=s.OnlineSpeechDenoiserConfig(model=s.OfflineSpeechDenoiserModelConfig(dpdfnet=s.OfflineSpeechDenoiserDpdfNetModelConfig(model=str(MODEL),attenuation_limit_db=0.0),num_threads=2,provider='cpu',debug=False))
    assert cfg.validate()
    t=time.perf_counter();den=s.OnlineSpeechDenoiser(cfg);den_cold=(time.perf_counter()-t)*1000
    assert den.sample_rate==16000
    hop=den.frame_shift_in_samples
    enhanced=replay(Pipeline(den),'enhanced')
    del den;gc.collect()
    result={'scope':'same fixed original natural AISHELL4 meeting, 7 sequential labeled intervals, five speakers, no overlap; direct 20ms paced SDK denoiser+ASR streaming, no hardware/mic, no waveform or transcript output; no known calibrated noise SNR','model_sha256':SHA,'sdk':s.__version__,'wav_sha256':fsha(wav),'seconds':len(pcm)/32000,'asr_cold_ms':asr_cold,'denoiser_cold_ms':den_cold,'denoiser_frame_shift_samples':hop,'raw':raw,'enhanced':enhanced}
    (D/'result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result,ensure_ascii=True))

def main():
    assert ROOT.drive.casefold()=='d:' and MODEL.drive.casefold()=='d:'
    pre=[]
    for _ in range(3):
        a=available();assert a>=9;pre.append(a);time.sleep(2)
    D.mkdir(exist_ok=True)
    out=D/'result.json';log=D/'worker.stderr';assert not out.exists() and not log.exists()
    base=Path.home()/'.octop-demo'/'portable';env=os.environ.copy();env.update(PYTHONPATH=str(base/'packages'),PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',TEMP=str(D),TMP=str(D),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
    with log.open('xb') as err:
        p=subprocess.Popen([str(base/'runtime'/'python.exe'),'-B',__file__,'--worker'],cwd=D,env=env,stdout=subprocess.PIPE,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        low=min(pre);peak={};deadline=time.monotonic()+150
        try:
            while p.poll() is None:
                a=available();low=min(low,a)
                for k,v in mem(p).items():peak[k]=max(peak.get(k,0),v)
                if a<6.01 or time.monotonic()>deadline:p.terminate();raise RuntimeError('resource guard stopped')
                time.sleep(.2)
            assert p.returncode==0,'worker failed; narrow stderr only'
        finally:
            if p.poll() is None:p.terminate();p.wait(timeout=5)
    data=json.loads(out.read_text('utf8'))
    data.update(preflight_available_gib=pre,min_available_gib=low,resources=peak,monitor_interval_ms=200,hard_stop_gib=6.01,worker_exit=p.returncode,stderr_bytes=log.stat().st_size)
    out.write_text(json.dumps(data,indent=2),encoding='utf8');print(json.dumps(data,ensure_ascii=True))
if __name__=='__main__':worker() if len(sys.argv)==2 and sys.argv[1]=='--worker' else main()
