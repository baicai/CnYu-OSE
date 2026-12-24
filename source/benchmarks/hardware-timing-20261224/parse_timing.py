import argparse, datetime as dt, json, math, re

def ns(s):
    sec,frac,zone=re.fullmatch(r'(.*?)(?:\.(\d{1,9}))?(Z|[+-]\d{2}:\d{2})',s).groups()
    stamp=dt.datetime.fromisoformat(sec+('+00:00' if zone=='Z' else zone))
    return int(stamp.timestamp())*10**9+int((frac or '').ljust(9,'0'))

def analyze(rows):
    active=None; trials=[]; rejected=0; bad=False
    stages={'bridge.recording_started':'capture_start','bridge.recording_finished':'capture_end','audio.received':'audio','asr.started':'asr_start','worker.start':'worker_start','worker.ready':'worker_ready','worker.transcribe_started':'worker_request','asr.result':'result','commands.execute_ok':'terminal','dictation.insert_ok':'terminal','dictation.sent_to_chat':'terminal'}
    failed={'bridge.recording_discarded','bridge.recording_up_ignored','audio.discarded','asr.failed','asr.empty','commands.blocked','commands.execute_failed','dictation.discarded','dictation.insert_failed','commands.read_failed'}
    for row in rows:
        stage=row.get('stage'); data=row.get('data',{}); ts=ns(row['at'])
        key=stages.get(stage)
        if stage=='bridge.key_received' and data.get('key')=='speech':
            if data.get('action')=='down':
                bad=active is not None
                if bad: rejected+=1
                active=(row['pid'],{'down':ts}); continue
            if data.get('action')=='up': key='up'
        if active is None or row.get('pid')!=active[0]: continue
        times=active[1]
        if stage in failed:
            active=None; rejected+=1; bad=False; continue
        if not key: continue
        if key in times or ts<max(times.values()): bad=True
        times[key]=ts
        if key=='terminal':
            seq=['down','capture_start','up','capture_end','audio','asr_start','result','terminal']
            if bad or any(k not in times for k in seq) or any(times[a]>times[b] for a,b in zip(seq,seq[1:])):
                rejected+=1
            else:
                pairs=[('down','capture_start'),('up','capture_end'),('up','asr_start'),('asr_start','result'),('up','result'),('result','terminal'),('up','terminal'),('worker_request','result'),('worker_start','worker_ready')]
                trials.append(dict(serial=len(trials)+1,cold='worker_start' in times,terminal=stage,ms={a+'_to_'+b:round((times[b]-times[a])/1e6,3) for a,b in pairs if a in times and b in times}))
            active=None; bad=False
    if active is not None: rejected+=1
    return trials,rejected

def main():
    p=argparse.ArgumentParser(description='Dedicated controlled Octop trace only; no raw text/identifiers in output')
    p.add_argument('trace',nargs='?'); p.add_argument('--self-test',action='store_true'); a=p.parse_args()
    if a.self_test:
        names=['bridge.key_received','bridge.recording_started','bridge.key_received','bridge.recording_finished','audio.received','asr.started','worker.transcribe_started','asr.result','dictation.insert_ok']
        rows=[dict(at=f'2026-12-24T12:00:00.{i*100000000:09d}+08:00',pid=123,stage=s,data={'key':'speech','action':('down' if i==0 else 'up'),'command_preview':'DO_NOT_EMIT'}) for i,s in enumerate(names)]
        r,n=analyze(rows); assert len(r)==1 and n==0 and r[0]['ms']['up_to_result']==500 and r[0]['ms']['up_to_terminal']==600 and 'DO_NOT_EMIT' not in json.dumps(r)
        assert analyze(rows[:-1])==( [], 1 )
        print('PASS synthetic timestamps only; incomplete trace rejected; private text omitted'); return
    if not a.trace: p.error('explicit dedicated trace required')
    with open(a.trace,encoding='utf-8') as f: rows=[json.loads(line) for line in f if line.strip()]
    r,n=analyze(rows); summary={}
    for label,cold in [('cold',True),('warm',False)]:
        subset=[x for x in r if x['cold']==cold]; by={}
        for k in sorted({k for x in subset for k in x['ms']}):
            vals=sorted(x['ms'][k] for x in subset if k in x['ms'])
            by[k]={'n':len(vals),'p50':vals[math.ceil(.5*len(vals))-1],'p95':vals[math.ceil(.95*len(vals))-1]}
        summary[label]=by
    print(json.dumps(dict(complete=len(r),rejected=n,trials=r,summary=summary),indent=2))
if __name__=='__main__': main()
