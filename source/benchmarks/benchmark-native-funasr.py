"""Native FunASR ONNX, exact source Paraformer small, fixed public speech only.
Arguments: samples_root native_environment_root output_json. No network or audio generation.
"""
import base64, hashlib, io, json, os, queue, subprocess, sys, threading, time, wave
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location('helpers',Path(__file__).with_name('benchmark-offline-whisper.py'))
h=module_from_spec(spec);spec.loader.exec_module(h)
HASHES={'model_quant.onnx':'246cf7551f0cd8f1a320a02ea5f145c8df2c433703f55cd6a67f4006cfe87c9f','config.yaml':'ad17decfc358cbf3f65ee6a18e44258cc8ff81662bcffc6da4cd11a5e3a3a2de','am.mvn':'29b3c740a2c0cfc6b308126d31d7f265fa2be74f3bb095cd2f143ea970896ae5','tokens.json':'af1ac50dae95f5c10101c5aa089bf19ceaf046f0873fe1354e9fc2cd574a9763'}
def worker(model):
    def no_network(event,args):
        if event in ('socket.connect','socket.getaddrinfo','socket.sendto','subprocess.Popen'):
            raise RuntimeError('benchmark local-only guard')
    sys.addaudithook(no_network)
    import numpy as np, importlib.metadata as md
    from funasr_onnx import Paraformer
    # Avoid triggering model export or remote fallback.
    assert all(h.sha(model/k)==v for k,v in HASHES.items())
    rec=Paraformer(str(model),batch_size=1,device_id=-1,quantize=True,intra_op_num_threads=2)
    print(json.dumps({'ready':True,'runtime':md.version('funasr-onnx'),'ort':md.version('onnxruntime')}),flush=True)
    for line in sys.stdin:
        with wave.open(io.BytesIO(base64.b64decode(json.loads(line)['wavBase64']))) as w:
            assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,'NONE')
            audio=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype('float32')/32768
        cpu_start=time.process_time()
        rows=rec(audio)
        cpu_ms=(time.process_time()-cpu_start)*1000
        assert len(rows)==1 and 'preds' in rows[0]
        pred=rows[0]['preds']
        text=pred[0] if isinstance(pred,tuple) else pred
        assert isinstance(text,str)
        class SelfHandle: pass
        proc=SelfHandle();h.ctypes.windll.kernel32.GetCurrentProcess.restype=h.wintypes.HANDLE
        proc._handle=h.ctypes.windll.kernel32.GetCurrentProcess()
        print(json.dumps({'text':text,'cpu_ms':cpu_ms,**h.memory(proc)},ensure_ascii=False),flush=True)
def main(root,runroot,out,resource_only=False):
    root,runroot,out=map(h.require_d_research_path,(root,runroot,out))
    model=h.require_d_research_path(os.environ.get('CNYU_OSE_NATIVE_FUNASR_MODEL_DIR',str(runroot/'model')))
    assert all(h.sha(model/k)==v for k,v in HASHES.items())
    repo=Path(__file__).resolve().parents[2]
    python=runroot/'venv'/'Scripts'/'python.exe'
    env=os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',TEMP=str(runroot),TMP=str(runroot),NUMBA_CACHE_DIR=str(runroot/'numba'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
    env.pop('PYTHONPATH',None)
    result={'resource_scope':'one preselected first frozen row per cohort' if resource_only else 'all frozen rows','model':'Native source Paraformer small quantized (not Sherpa derived graph)','runtime':'funasr-onnx 0.4.13 / onnxruntime 1.32.0', 'threads':2,'mode':'whole WAV IPC; local Python connection audit deny; no true partial, physical key, or OS-firewall claim','model_hashes':HASHES,'cohorts':{}}
    for name,mixed,n,units in [('aishell-stratified-20261224',False,13,173),('ascend-mixed-20261224',True,7,107)]:
        d=root/name;e=json.loads((repo/'doc'/'evidence'/(name+'-sample-hashes.json')).read_text(encoding='utf8'))
        mp=d/'samples.json';assert h.sha(mp)==e['source_manifest_sha256']
        manifest=json.loads(mp.read_text(encoding='utf-8-sig'));assert len(manifest)==n and {x['row_idx']:x['sha256'] for x in manifest}=={x['public_row_index']:x['audio_sha256'] for x in e['samples']}
        if resource_only:manifest=manifest[:1]
        rows=[];cold=[]
        for run in range(1 if resource_only else 3):
            # Protect parallel soak, refuse starting a worker when available memory is low.
            class MS(h.ctypes.Structure):
                _fields_=[('dwLength',h.wintypes.DWORD),('dwMemoryLoad',h.wintypes.DWORD)]+[(k,h.ctypes.c_ulonglong) for k in ('ullTotalPhys','ullAvailPhys','ullTotalPageFile','ullAvailPageFile','ullTotalVirtual','ullAvailVirtual','ullAvailExtendedVirtual')]
            v=MS();v.dwLength=h.ctypes.sizeof(v);assert h.ctypes.windll.kernel32.GlobalMemoryStatusEx(h.ctypes.byref(v));assert v.ullAvailPhys>=6*1024**3
            t=time.perf_counter()
            p=subprocess.Popen([str(python),'-B',str(Path(__file__).resolve()),'--worker',str(model)],cwd=runroot,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf8',bufsize=1,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            q=queue.Queue()
            def reader(pipe=p.stdout):
                for line in pipe:q.put(line)
                q.put(None)
            threading.Thread(target=reader,daemon=True).start()
            def read():
                v=q.get(timeout=60);assert v is not None,'worker ended before response'
                return json.loads(v)
            try:
                v=read();assert (v['ready'],v['runtime'],v['ort'])==(True,'0.4.13','1.32.0')
                cold.append(round((time.perf_counter()-t)*1000,3))
                for step,x in enumerate(manifest[run::3]):
                    f=d/x['file'];assert h.sha(f)==x['sha256']
                    with wave.open(str(f)) as w:
                        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,'NONE')
                        duration=w.getnframes()/16000
                    payload=json.dumps({'wavBase64':base64.b64encode(f.read_bytes()).decode('ascii')})
                    t=time.perf_counter()
                    p.stdin.write(payload+'\n');p.stdin.flush();a=read()
                    dt=(time.perf_counter()-t)*1000;cpu=a['cpu_ms']
                    ref=h.tokens(x['text'],mixed);hyp=h.tokens(a['text'],mixed)
                    rows.append({'row':x['row_idx'],'bytes_sha256':x['sha256'],'phase':'first_request' if step==0 else 'warm','duration_s':duration,'edits':h.distance(ref,hyp),'ref_units':len(ref),'ipc_ms':round(dt,3),'rtf':round(dt/1000/duration,5),'cpu_ms':round(cpu,3),'peak_ws':a['peak_ws'],'peak_commit':a['peak_commit']})
            finally:
                if p.stdin:p.stdin.close()
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:p.kill();p.wait()
        if resource_only:units=sum(x['ref_units'] for x in rows); assert len(rows)==1
        else: assert len(rows)==n and sum(x['ref_units'] for x in rows)==units
        s={'rows':rows,'startup_ms':cold,'total_edits':sum(x['edits'] for x in rows),'units':units,'error_rate':sum(x['edits'] for x in rows)/units,'peak_ws':max(x['peak_ws'] for x in rows),'peak_commit':max(x['peak_commit'] for x in rows)}
        for group,sub in [('all',rows),('first',[x for x in rows if x['phase']=='first_request']),('warm',[x for x in rows if x['phase']=='warm'])]:
            s[group]={k:h.pp([x[k] for x in sub]) for k in ['ipc_ms','rtf','cpu_ms']}
        result['cohorts'][name]=s
        out.write_text(json.dumps(result,indent=2),encoding='utf8')
        print(name,json.dumps({k:v for k,v in s.items() if k!='rows'}),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='--worker':worker(Path(sys.argv[2]))
    else:main(*(Path(x) for x in sys.argv[1:4]),resource_only='--resource-only' in sys.argv[4:])
