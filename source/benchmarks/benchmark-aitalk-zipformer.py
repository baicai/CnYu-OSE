"""Repeat fixed 20ms IPC streaming test with AITalk's exact existing FP32 joiner.
Use only existing source corpus and model directory. No writes outside output path.
"""
import base64, hashlib, json, math, os, queue, statistics, subprocess, sys, threading, time, wave
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec
helper=Path(__file__).with_name('benchmark-offline-whisper.py')
spec=spec_from_file_location('helpers',helper);h=module_from_spec(spec);spec.loader.exec_module(h)
HASHES={'encoder-epoch-99-avg-1.int8.onnx':'8fa764187a261844f859d7143ebaa563af5d10adfece4c18a8f414c88cba2a9b','decoder-epoch-99-avg-1.onnx':'2e3b5ec371f8899ee6acd829fd753ba45772df57a91bdf37cde3136354e7db7d','joiner-epoch-99-avg-1.onnx':'5f2adc585dd1bec6421c8bb8660d2a73fc8b9ceb24491ef51399ba2a2f0fc31b','tokens.txt':'a8e0e4ec53810e433789b54a5c0134a7eaa2ffca595a6334d54c00da858841d3'}
def worker(model):
    import numpy as np,sherpa_onnx
    r=sherpa_onnx.OnlineRecognizer.from_transducer(tokens=str(model/'tokens.txt'),encoder=str(model/'encoder-epoch-99-avg-1.int8.onnx'),decoder=str(model/'decoder-epoch-99-avg-1.onnx'),joiner=str(model/'joiner-epoch-99-avg-1.onnx'),num_threads=2,sample_rate=16000,feature_dim=80,provider='cpu',enable_endpoint_detection=False,decoding_method='greedy_search',debug=False)
    print(json.dumps({'ready':True,'runtime':sherpa_onnx.__version__}),flush=True)
    s=None
    for line in sys.stdin:
        q=json.loads(line);t=time.perf_counter();c=time.process_time()
        a=q['action']
        if a=='start':s=r.create_stream()
        elif a=='chunk':
            b=base64.b64decode(q['pcm'],validate=True);assert len(b)<=640 and len(b)%2==0
            s.accept_waveform(16000,np.frombuffer(b,dtype='<i2').astype(np.float32)/32768)
        elif a=='finish':s.input_finished()
        else:raise ValueError('invalid action')
        i=0
        while r.is_ready(s):
            r.decode_stream(s);i+=1
            assert i<=500
        text=r.get_result(s)
        if a=='finish':s=None
        print(json.dumps({'text':text,'worker_wall_ms':(time.perf_counter()-t)*1000,'worker_cpu_ms':(time.process_time()-c)*1000}),flush=True)
def main(root,model,out):
    root,model,out=map(h.require_d_research_path,(root,model,out))
    assert all(h.sha(model/k)==v for k,v in HASHES.items())
    repo=Path(__file__).resolve().parents[2]
    portable=Path(os.environ.get('CNYU_OSE_OCTOP_ROOT',str(Path.home()/'.octop-demo')))/'portable'
    env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(portable/'packages'),PYTHONUTF8='1',TEMP=str(out.parent),TMP=str(out.parent))
    result={'model':'AITalk exact pre-existing streaming Zipformer INT8 encoder FP32 decoder FP32 joiner','model_hashes':HASHES,'threads':2,'mode':'20ms PCM16 wall clock paced IPC, explicit finish, no endpoint detection or physical key event','cohorts':{}}
    for name,mixed,n,units in [('aishell-stratified-20261224',False,13,173),('ascend-mixed-20261224',True,7,107)]:
        d=root/name;e=json.loads((repo/'doc'/'evidence'/(name+'-sample-hashes.json')).read_text(encoding='utf-8'))
        mp=d/'samples.json';assert h.sha(mp)==e['source_manifest_sha256']
        manifest=json.loads(mp.read_text(encoding='utf-8-sig'));assert {x['row_idx']:x['sha256'] for x in manifest}=={x['public_row_index']:x['audio_sha256'] for x in e['samples']} and len(manifest)==n
        rows=[];cold=[];empty=[]
        for run in range(3):
            t=time.perf_counter()
            p=subprocess.Popen([str(portable/'runtime'/'python.exe'),'-B',str(Path(__file__).resolve()),'--worker',str(model)],cwd=out.parent,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',bufsize=1,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            q=queue.Queue()
            def reader(pipe=p.stdout):
                for line in pipe:q.put(line)
                q.put(None)
            threading.Thread(target=reader,daemon=True).start()
            def read():
                v=q.get(timeout=30);assert v is not None
                return json.loads(v)
            def req(obj):
                t=time.perf_counter()
                p.stdin.write(json.dumps(obj)+'\n');p.stdin.flush()
                a=read();return a,(time.perf_counter()-t)*1000
            try:
                a=read();assert a['ready'] and a['runtime']=='2.0.1'
                cold.append(round((time.perf_counter()-t)*1000,3))
                for step,x in enumerate(manifest[run::3]):
                    f=d/x['file'];assert h.sha(f)==x['sha256']
                    with wave.open(str(f)) as w:
                        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,'NONE')
                        duration=w.getnframes()/16000;pcm=w.readframes(w.getnframes())
                    a,start=req({'action':'start'});assert not a['text']
                    begin=time.perf_counter();partials=[];lat=[];cpu=0.;worker=0.;late=[]
                    for i in range(0,len(pcm),640):
                        chunk=pcm[i:i+640];target=begin+(i+len(chunk))/32000
                        time.sleep(max(0,target-time.perf_counter()))
                        late.append(max(0,(time.perf_counter()-target)*1000))
                        a,rt=req({'action':'chunk','pcm':base64.b64encode(chunk).decode('ascii')})
                        lat.append(rt);cpu+=a['worker_cpu_ms'];worker+=a['worker_wall_ms']
                        partials.append(((time.perf_counter()-begin)*1000,h.tokens(a['text'],mixed)))
                    a,fms=req({'action':'finish'});end_ms=(time.perf_counter()-(begin+duration))*1000
                    final=h.tokens(a['text'],mixed);ref=h.tokens(x['text'],mixed)
                    cpu+=a['worker_cpu_ms'];worker+=a['worker_wall_ms']
                    observed=next((t for t,s in partials if s),None)
                    stable=next((t for i,(t,s) in enumerate(partials) if s and final[:len(s)]==s and all(z[:len(s)]==s for _,z in partials[i:])),None)
                    rows.append({'row':x['row_idx'],'sha256':x['sha256'],'phase':'first' if step==0 else 'warm','duration_s':duration,'edits':h.distance(ref,final),'ref_units':len(ref),'first_nonempty_ms':observed,'first_stable_ms':stable,'finish_ms':fms,'planned_end_ms':end_ms,'max_schedule_lag_ms':max(late),'rtf':(sum(lat)+fms+start)/1000/duration,'worker_rtf':worker/1000/duration,'cpu_ms':cpu,**h.memory(p)})
                a,_=req({'action':'start'});assert not a['text']
                a,_=req({'action':'finish'});empty.append(not bool(a['text']))
            finally:
                if p.stdin:p.stdin.close()
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:p.kill();p.wait()
        assert len(rows)==n and sum(x['ref_units'] for x in rows)==units
        s={'rows':rows,'startup_ms':cold,'empty_no_text':empty,'errors':sum(x['edits'] for x in rows),'ref_units':units,'error_rate':sum(x['edits'] for x in rows)/units,'peak_ws':max(x['peak_ws'] for x in rows),'peak_commit':max(x['peak_commit'] for x in rows)}
        for group,sub in [('all',rows),('first',[x for x in rows if x['phase']=='first']),('warm',[x for x in rows if x['phase']=='warm'])]:
            s[group]={k:{'n':len([x[k] for x in sub if x[k] is not None]),**h.pp([x[k] for x in sub if x[k] is not None])} for k in ['first_nonempty_ms','first_stable_ms','finish_ms','planned_end_ms','rtf','worker_rtf','cpu_ms','max_schedule_lag_ms']}
        result['cohorts'][name]=s
        out.write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(name,json.dumps({k:v for k,v in s.items() if k!='rows'}),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='--worker':worker(Path(sys.argv[2]))
    else:main(*(Path(x) for x in sys.argv[1:]))
