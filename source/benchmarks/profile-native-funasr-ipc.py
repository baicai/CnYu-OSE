"""Paired stage profiling of pinned native FunASR; 4 existing fixtures, no new model.
Usage: python -B profile-native-funasr-ipc.py samples_root native_root out_json
Only scalar stage times and output equivalence are recorded. No transcripts persisted.
"""
import base64, hashlib, importlib.util, json, os, statistics, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
adapter=module('ipc_adapter',ROOT/'source/adapters/native_funasr_ipc.py')
h=module('native_helpers',ROOT/'source/benchmarks/benchmark-offline-whisper.py')
harness=module('resident_harness',ROOT/'source/benchmarks/benchmark-resident-funasr-ipc.py')
harness.WORKER=Path(__file__).resolve()
class Profiler:
    def __init__(self):
        self.enabled=False;self.stages={}
    def record(self,name,fn,*args,**kwargs):
        if not self.enabled:return fn(*args,**kwargs)
        w=time.perf_counter();c=time.process_time()
        try:return fn(*args,**kwargs)
        finally:
            x=self.stages.setdefault(name,{'wall_ms':0.,'cpu_ms':0.,'calls':0})
            x['wall_ms']+=(time.perf_counter()-w)*1000
            x['cpu_ms']+=(time.process_time()-c)*1000;x['calls']+=1
    def wrap(self,obj,name,label):
        fn=getattr(obj,name)
        def invoke(*args,**kwargs):return self.record(label,fn,*args,**kwargs)
        setattr(obj,name,invoke)
def worker(model):
    sys.addaudithook(adapter.no_network)
    import importlib.metadata as md
    import numpy as np
    from funasr_onnx import Paraformer
    import funasr_onnx.paraformer_bin as pb
    assert md.version('funasr-onnx')=='0.4.13' and md.version('onnxruntime')=='1.32.0'
    assert all(adapter.digest(model/k)==v for k,v in adapter.HASHES.items())
    allowed=adapter.fixture_hashes()
    rec=Paraformer(str(model),batch_size=1,device_id=-1,quantize=True,intra_op_num_threads=2)
    profiler=Profiler()
    for attr in ('load_data','extract_feat','infer','decode'):
        profiler.wrap(rec,attr,attr)
    for attr in ('fbank','lfr_cmvn'):
        profiler.wrap(rec.frontend,attr,attr)
    # This is the actual ORT Python API that invokes native graph execution.
    profiler.wrap(rec.ort_infer.session,'run','ort_session_run')
    for attr in ('sentence_postprocess','sentence_postprocess_sentencepiece','time_stamp_lfr6_onnx'):
        profiler.wrap(pb,attr,attr)
    profiler.wrap(adapter.base64,'b64decode','base64_decode')
    adapter.emit({'ready':True,'workerPid':os.getpid(),'researchFixtures':len(allowed),'resources':adapter.resources()})
    for line in iter(adapter.receive_line,None):
        try:
            w0=time.perf_counter();c0=time.process_time()
            preview=json.loads(line.decode('utf8','strict'))
            rid=preview['requestId']
            assert isinstance(rid,str) and rid.startswith('pair-')
            profiler.enabled=rid.endswith('-profile');profiler.stages={}
            q0=time.perf_counter()
            checked_id,frames=adapter.parse_request(line,allowed)
            assert checked_id==rid
            parse_ms=(time.perf_counter()-q0)*1000
            q0=time.perf_counter()
            audio=np.frombuffer(frames,dtype='<i2').astype('float32')/32768
            convert_ms=(time.perf_counter()-q0)*1000
            c=time.process_time();t=time.perf_counter();rows=rec(audio)
            rec_wall=(time.perf_counter()-t)*1000;rec_cpu=(time.process_time()-c)*1000
            q0=time.perf_counter()
            assert len(rows)==1 and 'preds' in rows[0]
            pred=rows[0]['preds'];text=pred[0] if isinstance(pred,tuple) else pred
            assert isinstance(text,str) and '\ufffd' not in text
            result_fields_ms=(time.perf_counter()-q0)*1000
            response={'requestId':rid,'text':text.strip(),'profiled':profiler.enabled,'parse_validation_ms':parse_ms,'pcm_conversion_ms':convert_ms,'rec_wall_ms':rec_wall,'rec_cpu_ms':rec_cpu,'result_fields_ms':result_fields_ms,'stages':profiler.stages,'resources':adapter.resources()}
            # Measure final serialization itself separately; final stdout flush
            # remains part of the caller IPC residual, not claimed observable.
            t=time.perf_counter();json.dumps(response,ensure_ascii=False,separators=(',',':'))
            response['serialization_probe_ms']=(time.perf_counter()-t)*1000
            response['worker_wall_before_emit_ms']=(time.perf_counter()-w0)*1000
            response['worker_cpu_before_emit_ms']=(time.process_time()-c0)*1000
            adapter.emit(response)
        except Exception:
            adapter.emit({'error':'recognition-failed'})
def main(samples,native,out):
    samples,native,out=map(h.require_d_research_path,(samples,native,out))
    items=harness.fixture_payloads(samples)
    durations={}
    for n in ('aishell-stratified-20261224','ascend-mixed-20261224'):
        d=samples/n;e=json.loads((ROOT/'doc/evidence'/(n+'-sample-hashes.json')).read_text(encoding='utf8'))
        p=d/'samples.json';assert hashlib.sha256(p.read_bytes()).hexdigest()==e['source_manifest_sha256']
        import wave
        for x in json.loads(p.read_text(encoding='utf-8-sig'))[:2]:
            with wave.open(str(d/x['file'])) as w:durations[n,x['row_idx']]=w.getnframes()/16000
    s=harness.Session(native);pairs=[]
    try:
        cold,res=s.start()
        for i,x in enumerate(items):
            original=base64.b64decode(x['wavBase64'],validate=True)
            assert hashlib.sha256(original).hexdigest()==x['sha256']
            texts={};measurements={}
            # Alternate order to avoid always profiling a second/warmed clip.
            order=('control','profile') if i%2==0 else ('profile','control')
            for kind in order:
                t=time.perf_counter();encoded=base64.b64encode(original).decode('ascii');encode_ms=(time.perf_counter()-t)*1000
                expected=f'pair-{i}-{kind}'
                a,ipc=s.request({'requestId':expected,'wavBase64':encoded})
                assert a['requestId']==expected and a['profiled']==(kind=='profile') and a['text']
                texts[kind]=a.pop('text')
                a.pop('requestId')
                a['parent_encode_ms']=encode_ms;a['ipc_ms']=ipc
                a['ipc_minus_worker_before_emit_ms']=ipc-a['worker_wall_before_emit_ms']
                measurements[kind]=a
            assert all(k in measurements['profile']['stages'] for k in ('extract_feat','infer','ort_session_run','decode','base64_decode'))
            p=measurements['profile']['stages']
            assert p['ort_session_run']['calls']==1 and p['extract_feat']['calls']==1 and p['decode']['calls']==1
            assert measurements['control']['stages']=={}
            mixed=x['cohort'].startswith('ascend')
            equal=h.tokens(texts['profile'],mixed)==h.tokens(texts['control'],mixed)
            pairs.append({'row':x['row'],'cohort':x['cohort'],'fixture_sha256':x['sha256'],'duration_s':durations[x['cohort'],x['row']],'order':list(order),'outputs_exact_equal':texts['profile']==texts['control'],'outputs_normalized_equal':equal,'measurements':measurements})
            print(x['row'],json.dumps({'control_ipc_ms':measurements['control']['ipc_ms'],'profile_ipc_ms':measurements['profile']['ipc_ms'],'profile_rec_ms':measurements['profile']['rec_wall_ms'],'profile_ort_ms':p['ort_session_run']['wall_ms'],'equal':equal}),flush=True)
        assert s.close()
        s=None
        o={'scope':'4 same existing public fixtures, alternating order per pair, 8 total one-worker calls, no independent accuracy re-count; stages nested (do not sum nested parent/child), no physical input or OS scheduling trace','cold_ready_ms':cold,'initial_resources':res,'runtime':'funasr-onnx 0.4.13 / ORT1.32.0, CPU threads2, stock config, no model changes','worker_terminated':True,'pairs':pairs}
        out.write_text(json.dumps(o,indent=2),encoding='utf8')
    finally:
        if s:s.close()
if __name__=='__main__':
    if len(sys.argv)==2:worker(Path(sys.argv[1]).resolve())
    else:main(*(Path(x) for x in sys.argv[1:]))
