"""One frozen original ASCEND positive test row, baseline then optional context.
Actual native call checkpoints; no text/audio persisted. Each arm a distinct
process with an independent <=60s guard and max 32 decoder calls per drain.
"""
import hashlib,json,os,re,subprocess,sys,time,wave,statistics
from pathlib import Path
from verify_natural_overlap_voxlock import available,mem,edit,fsha
import verify_frozen_hotwords as old

ROOT=old.ROOT; SOURCE=old.SOURCE; MODEL=old.OLD
D=ROOT/'data'/'workspace'/'hotword-single-diagnostic-20261225'
ROW=667; STEP_LIMIT=10.0; STARTUP_LIMIT=30.0; DEADLINE=60.0
def configure(row):
    global D,ROW
    assert row in (667,748,917,989,1081,1153,1247), 'fixed permitted diagnostics only'
    ROW=row
    D=ROOT/'data'/'workspace'/('hotword-single-diagnostic-20261225' if row==667 else 'hotword-negative-%d-20261225'%row)

def summarize(records):
    starts={};timings={};last=None
    for x in records:
        last=x;phase=x['phase'];i=x['id']
        if x['edge']=='begin':starts[i]=x
        elif x['edge']=='end':
            s=starts.pop(i);assert s['phase']==phase
            timings.setdefault(phase,[]).append(x['ms']-s['ms'])
    summary={k:{'count':len(v),'total_ms':sum(v),'max_ms':max(v),'median_ms':statistics.median(v)} for k,v in timings.items()}
    return {'phases':summary,'last_checkpoint':last,'unfinished':list(starts.values()),'checkpoints':len(records)}

def worker(arm):
    assert arm in ('baseline','hotwords')
    out=D/arm;trace=out/'trace.jsonl';t0=time.perf_counter();seq=0
    with trace.open('x',encoding='utf8') as f:
        def mark(i,phase,edge,chunk):
            f.write(json.dumps({'id':i,'phase':phase,'edge':edge,'ms':(time.perf_counter()-t0)*1000,'chunk':chunk},separators=(',',':'))+'\n');f.flush()
        def call(phase,fn,chunk=None):
            nonlocal seq
            seq+=1;i=seq;mark(i,phase,'begin',chunk);value=fn();mark(i,phase,'end',chunk);return value
        def imports():
            import numpy as np
            import sherpa_onnx as s
            return np,s
        np,s=call('runtime_import',imports)
        from session import SpeechSession
        assert s.__version__=='2.0.1'
        def verify_assets():
            data=json.loads((ROOT/'doc'/'evidence'/'hotword-topic-lexicon-20261225.json').read_text('utf8'))
            words=data['terms'];assert hashlib.sha256(json.dumps(words,ensure_ascii=True,separators=(',',':')).encode()).hexdigest()==old.LEX_SHA
            vocab=words[8:];assert len(vocab)==8 and all(re.fullmatch(r'[\u3400-\u9fff]+',w) for w in vocab)
            tokens={x.rsplit(' ',1)[0] for x in (MODEL/'tokens.txt').read_text('utf8').splitlines()}
            assert all(c in tokens for w in vocab for c in w)
            for x in json.loads((MODEL/'official-manifest.json').read_text('utf-8-sig')):
                p=MODEL/x['name'];assert p.stat().st_size==x['size']
                if p.name=='tokens.txt':
                    b=p.read_bytes();actual=hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()
                else:actual=fsha(p)
                assert actual==x['etag']
            e=json.loads((ROOT/'doc'/'evidence'/'ascend-mixed-20261224-sample-hashes.json').read_text('utf8'))
            mf=SOURCE/'samples.json';assert fsha(mf)==e['source_manifest_sha256']
            rows=json.loads(mf.read_text('utf-8-sig'));lookup={x['public_row_index']:x['audio_sha256'] for x in e['samples']}
            assert len(rows)==7 and {x['row_idx']:x['sha256'] for x in rows}==lookup
            terms=[old.normalize(x) for x in vocab]
            gold=[old.counts(old.normalize(x['text']),terms) for x in rows]
            assert sum(map(sum,gold))==1 and sum(sum(x)>0 for x in gold)==1 and sum(len(old.normalize(x['text'])) for x in rows)==107
            [row]=[x for x in rows if x['row_idx']==ROW]
            ref=old.normalize(row['text']);assert (len(ref),sum(old.counts(ref,terms)))=={667:(13,1),748:(17,0),917:(16,0),989:(5,0),1081:(26,0),1153:(16,0),1247:(14,0)}[ROW]
            p=SOURCE/row['file'];assert fsha(p)==row['sha256']==lookup[ROW]
            with wave.open(str(p),'rb') as w:
                assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,'NONE')
                pcm=w.readframes(w.getnframes())
            return vocab,terms,ref,row['sha256'],pcm
        vocab,terms,reference,digest,pcm=call('asset_verify',verify_assets)
        t=time.perf_counter()
        r=call('recognizer_load',lambda:s.OnlineRecognizer.from_transducer(tokens=str(MODEL/'tokens.txt'),encoder=str(MODEL/'encoder-epoch-99-avg-1.int8.onnx'),decoder=str(MODEL/'decoder-epoch-99-avg-1.onnx'),joiner=str(MODEL/'joiner-epoch-99-avg-1.int8.onnx'),num_threads=2,sample_rate=16000,feature_dim=80,provider='cpu',enable_endpoint_detection=False,decoding_method='modified_beam_search',max_active_paths=4,hotwords_score=1.5,modeling_unit='cjkchar',debug=False))
        cold=(time.perf_counter()-t)*1000
        class Adapter:
            def __init__(self):self.stream=None;self.chunks=0;self.decoder_calls=0;self.max_drain=0
            def start(self):self.stream=call('create_stream',lambda:r.create_stream('/'.join(vocab)) if arm=='hotwords' else r.create_stream())
            def drain(self):
                n=0
                while call('is_ready',lambda:r.is_ready(self.stream),self.chunks):
                    if n>=32:raise RuntimeError('per-drain safety count')
                    call('decode_stream',lambda:r.decode_stream(self.stream),self.chunks);n+=1;self.decoder_calls+=1
                self.max_drain=max(self.max_drain,n)
            def chunk(self,b):
                self.chunks+=1
                call('accept_waveform',lambda:self.stream.accept_waveform(16000,np.frombuffer(b,dtype='<i2').astype(np.float32)/32768.0),self.chunks)
                self.drain();return call('get_result',lambda:r.get_result(self.stream),self.chunks)
            def finish(self):
                call('input_finished',lambda:self.stream.input_finished(),self.chunks)
                self.drain();return call('get_final_result',lambda:r.get_result(self.stream),self.chunks)
            def close(self):self.stream=None
        a=Adapter();ss=SpeechSession('single-'+arm,a)
        assert ss.start()==[];start=time.perf_counter();events=[]
        for j in range(0,len(pcm),640):
            c=pcm[j:j+640];time.sleep(max(0,start+(j+len(c))/32000-time.perf_counter()))
            for e in ss.feed(c):assert e.phase!='error';events.append((time.perf_counter(),e))
        t=time.perf_counter();terminal=ss.finish();end=time.perf_counter()
        assert len(terminal)==1 and terminal[0].committable and terminal[0].phase=='final' and not any(e.committable for _,e in events)
        text=old.normalize(terminal[0].text);ps=[(ms,old.normalize(e.text)) for ms,e in events if e.phase=='partial']
        stable=next((ms for i,(ms,z) in enumerate(ps) if z and z==text[:len(z)] and all(q[:len(z)]==z for _,q in ps[i:])),None)
        g=old.counts(reference,terms);found=old.counts(text,terms)
        result={'row':ROW,'sha256':digest,'arm':arm,'reference_units':len(reference),'mixed_edits':edit(reference,text),'truth_occurrences':sum(g),'caught_occurrences':sum(min(x,y) for x,y in zip(g,found)),'extra_occurrences':sum(max(0,y-x) for x,y in zip(g,found)),'output_units':len(text),'cold_ms':cold,'first_nonempty_ms':(ps[0][0]-start)*1000 if ps else None,'first_stable_ms':(stable-start)*1000 if stable is not None else None,'clip_end_to_final_ms':(end-start-len(pcm)/32000)*1000,'finish_to_final_ms':(end-t)*1000,'partial_events':len(ps),'committable_final_count':1,'chunks':a.chunks,'decoder_calls':a.decoder_calls,'maximum_decoder_calls_per_drain':a.max_drain}
        (out/'result.json').write_text(json.dumps(result,indent=2),encoding='utf8')

def read_trace(path):
    if not path.exists():return []
    rows=[]
    for line in path.read_text('utf8').splitlines():
        try:rows.append(json.loads(line))
        except json.JSONDecodeError:pass # final partial line only
    return rows

def run_arm(arm):
    out=D/arm;out.mkdir()
    trace=out/'trace.jsonl';log=out/'worker.stderr';result=out/'result.json'
    base=Path.home()/'.octop-demo'/'portable';env=os.environ.copy()
    env.update(PYTHONPATH=str(base/'packages'),PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',TEMP=str(out),TMP=str(out),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
    before=available();assert before>=8
    low=before;peak={};reason=None;start=time.monotonic();last_key=None;last_time=start
    with log.open('xb') as err:
        p=subprocess.Popen([str(base/'runtime'/'python.exe'),'-B',__file__,'--worker',arm,str(ROW)],cwd=out,env=env,stdout=subprocess.DEVNULL,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        try:
            while p.poll() is None:
                now=time.monotonic();a=available();low=min(low,a)
                for k,v in mem(p).items():peak[k]=max(peak.get(k,0),v)
                rows=read_trace(trace);last=rows[-1] if rows else None
                key=(last['id'],last['edge']) if last else None
                if key!=last_key:last_key=key;last_time=now
                if a<6.01:reason='memory_floor'
                elif now-start>DEADLINE:reason='arm_deadline'
                elif last and last['edge']=='begin' and now-last_time>(STARTUP_LIMIT if last['phase'] in ('runtime_import','asset_verify','recognizer_load') else STEP_LIMIT):reason='native_step_deadline'
                elif not last and now-start>STARTUP_LIMIT:reason='no_checkpoint'
                if reason:p.terminate();break
                time.sleep(.2)
            p.wait(timeout=5)
        finally:
            if p.poll() is None:p.terminate();p.wait(timeout=5)
    rows=read_trace(trace);summary=summarize(rows)
    stderr=log.read_text('utf8',errors='replace').casefold()
    encoding_warning=any(x in stderr for x in ('encode hotwords failed','failed to encode','skip hotwords','unknown symbol','not in symbol','not found in symbol'))
    if reason is None and (p.returncode!=0 or not result.exists()):reason='worker_failure'
    if reason is None and encoding_warning:reason='hotword_encoding_warning'
    aggregate={'arm':arm,'reason':reason,'completed':reason is None,'worker_exit':p.returncode,'wall_ms':(time.monotonic()-start)*1000,'preflight_gib':before,'min_available_gib':low,'resources':peak,'stderr_bytes':log.stat().st_size,'encoding_warning':encoding_warning,'trace_summary':summary,'result':json.loads(result.read_text('utf8')) if reason is None else None}
    (out/'aggregate.json').write_text(json.dumps(aggregate,indent=2),encoding='utf8')
    return aggregate

def main(row=667):
    configure(row)
    assert ROOT.drive.casefold()=='d:' and MODEL.drive.casefold()=='d:' and not D.exists()
    D.mkdir();a=run_arm('baseline');arms=[a]
    if a['completed'] and available()>=8:arms.append(run_arm('hotwords'))
    result={'scope':'single previously frozen row %d only; baseline first, hotwords only after completed baseline; no new audio or model; diagnostic not complete seven-row test'%ROW,'deadline_seconds_per_arm':DEADLINE,'native_step_limit_seconds':STEP_LIMIT,'startup_step_limit_seconds':STARTUP_LIMIT,'max_decoder_calls_per_drain':32,'hard_stop_gib':6.01,'arms':arms}
    (D/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result,ensure_ascii=True));return result
if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--worker':
        configure(int(sys.argv[3]));worker(sys.argv[2])
    elif len(sys.argv)==1:main()
    elif sys.argv[1:] in (['--negative-pair'],['--negative-pair-2'],['--negative-pair-3']):
        selected={'--negative-pair':(748,917),'--negative-pair-2':(989,1081),'--negative-pair-3':(1153,1247)}[sys.argv[1]]
        for row in selected:
            if available()<10:break
            x=main(row)
            if len(x['arms'])!=2 or not all(a['completed'] for a in x['arms']):break
    else:raise SystemExit('diagnostic only')
