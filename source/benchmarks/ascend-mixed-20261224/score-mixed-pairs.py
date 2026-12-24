import re,unicodedata,json,math,statistics
from pathlib import Path
d=Path(__file__).resolve().parent
if d.drive and d.drive.casefold()!='d:':raise ValueError('OSE research output must resolve to D drive')
def tokenize(s):
    s=unicodedata.normalize('NFKC',s).casefold().replace('’',"'")
    return re.findall(r"[\u3400-\u9fff]|[a-z]+(?:'[a-z]+)?|[0-9]+",s)
def edit(a,b):
    dp=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):
            nxt.append(min(dp[j]+1,nxt[-1]+1,dp[j-1]+(x!=y)))
        dp=nxt
    return dp[-1]
def kind(t):
    if re.fullmatch(r'[\u3400-\u9fff]',t):return 'han'
    if t[0].isascii() and t[0].isalpha():return 'latin'
    return 'num'
def metrics(a,b):
    r=tokenize(a);h=tokenize(b)
    out={'mixed_ref_units':len(r),'mixed_edits':edit(r,h),'ref_token_counts':{k:sum(kind(t)==k for t in r) for k in ['han','latin','num']}}
    for k in ['han','latin','num']:
        x=[t for t in r if kind(t)==k];y=[t for t in h if kind(t)==k]
        out[k+'_stream_edits']=edit(x,y)
    return out
def p(v):
    v=sorted(v);return [round(statistics.median(v),3),round(v[math.ceil(.95*len(v))-1],3)]
m=json.loads((d/'samples.json').read_text(encoding='utf-8-sig'))
a=json.loads((d/'sensevoice-mixed-results.json').read_text(encoding='utf-8'));b=json.loads((d/'zipformer-mixed-results.json').read_text(encoding='utf-8'))
ids=[r['row_idx'] for r in m]
x={r['row_idx']:r for r in a['results']};y={r['row_idx']:r for r in b['results']}
assert set(ids)==set(x)==set(y) and len(ids)==len(x)==len(y)
assert all(x[i]['raw_reference']==y[i]['raw_reference'] for i in ids)
paired=[{'row_idx':i,'sv':metrics(x[i]['raw_reference'],x[i]['raw_hypothesis']),'zip':metrics(y[i]['raw_reference'],y[i]['raw_hypothesis'])} for i in ids]
out={'n':len(ids),'paired':paired}
for model,records in [('sv',x),('zip',y)]:
    p0=[r[model] for r in paired]
    total={k:sum(z[k] for z in p0) for k in ('mixed_ref_units','mixed_edits','han_stream_edits','latin_stream_edits','num_stream_edits')}
    total['ref_token_counts']={k:sum(z['ref_token_counts'][k] for z in p0) for k in ['han','latin','num']}
    total['mer']=total['mixed_edits']/total['mixed_ref_units']
    total['han_stream_er']=total['han_stream_edits']/max(1,total['ref_token_counts']['han'])
    total['latin_stream_er']=total['latin_stream_edits']/max(1,total['ref_token_counts']['latin'])
    out[model]=total
out['latency']={'sv_whole_ipc_ms':p([x[i]['request_reply_ms'] for i in ids]),'sv_rtf':p([x[i]['rtf'] for i in ids]),'sv_worker_cpu_ms':p([x[i]['worker_cpu_ms'] for i in ids]),'zip_first_stable_ms':p([y[i]['first_stable_from_clip_start_ms'] for i in ids if y[i]['first_stable_from_clip_start_ms'] is not None]),'zip_planned_end_ms':p([y[i]['from_planned_clip_end_to_final_ms'] for i in ids]),'zip_ipc_rtf':p([y[i]['ipc_rtf_excluding_real_time_sleep'] for i in ids]),'zip_worker_cpu_ms':p([y[i]['worker_cpu_ms'] for i in ids])}
(d/'mixed-paired-summary.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in out.items() if k!='paired'},ensure_ascii=False))
