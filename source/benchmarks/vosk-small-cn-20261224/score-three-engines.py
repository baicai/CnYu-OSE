import json,math,statistics,re,unicodedata
from pathlib import Path
d=Path(__file__).resolve().parent
if d.drive and d.drive.casefold()!='d:':raise ValueError('OSE research output must resolve to D drive')
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def tok(s):
    s=unicodedata.normalize('NFKC',s).casefold().replace('’',"'")
    return re.findall(r"[\u3400-\u9fff]|[a-z]+(?:'[a-z]+)?|[0-9]+",s)
def kind(t):return 'han' if re.fullmatch(r'[\u3400-\u9fff]',t) else 'latin' if t[0].isascii() and t[0].isalpha() else 'num'
def edit(a,b):
    dp=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):nxt.append(min(dp[j]+1,nxt[-1]+1,dp[j-1]+(x!=y)))
        dp=nxt
    return dp[-1]
def p(v):
    v=sorted(v);return [round(statistics.median(v),3),round(v[math.ceil(.95*len(v))-1],3)]
def metrics(a,b):
    r=tok(a);h=tok(b)
    return {'ref_units':len(r),'edits':edit(r,h),'ref_counts':{k:sum(kind(t)==k for t in r) for k in ('han','latin','num')},'stream_edits':{k:edit([t for t in r if kind(t)==k],[t for t in h if kind(t)==k]) for k in ('han','latin','num')}}
def ensure_same(source,records):
    ids=[x['row_idx'] for x in load(source/'samples.json')]
    maps=[{x['row_idx']:x for x in r['results']} for r in records]
    assert all(len(x)==len(ids)==len(r['results']) and set(x)==set(ids) for x,r in zip(maps,records))
    for i in ids:
        assert all(x[i]['reference']==maps[0][i]['reference'] for x in maps)
    return ids,maps
s=d.parent/'aishell-stratified-20261224'
r=[load(s/'sensevoice-stratified-results.json'),load(s/'zipformer-stratified-results.json'),load(d/'vosk-aishell-stratified-20261224-results.json')]
ids,maps=ensure_same(s,r)
out={'mandarin':{},'mixed':{}}
for name,subset in [('first10',ids[:10]),('all13',ids)]:
    total=sum(maps[0][i]['ref_characters'] for i in subset)
    out['mandarin'][name]={'n':len(subset),'ref_characters':total,**{k:{'errors':sum(m[i]['edit_distance'] for i in subset),'cer':sum(m[i]['edit_distance'] for i in subset)/total} for k,m in zip(('sensevoice','zipformer','vosk'),maps)}}
out['mandarin']['paired']=[{'row_idx':i,'ref_chars':maps[0][i]['ref_characters'],'sv_edits':maps[0][i]['edit_distance'],'zip_edits':maps[1][i]['edit_distance'],'vosk_edits':maps[2][i]['edit_distance']} for i in ids]
s=d.parent/'ascend-mixed-20261224'
r=[load(s/'sensevoice-mixed-results.json'),load(s/'zipformer-mixed-results.json'),load(d/'vosk-ascend-mixed-20261224-results.json')]
ids,maps=ensure_same(s,r)
out['mixed']['paired']=[{'row_idx':i,**{k:metrics(m[i]['raw_reference'],m[i]['raw_hypothesis']) for k,m in zip(('sensevoice','zipformer','vosk'),maps)}} for i in ids]
for name in ('sensevoice','zipformer','vosk'):
    z=[x[name] for x in out['mixed']['paired']]
    total=sum(x['ref_units'] for x in z);err=sum(x['edits'] for x in z)
    out['mixed'][name]={'ref_units':total,'edits':err,'mer':err/total,'ref_counts':{k:sum(x['ref_counts'][k] for x in z) for k in ('han','latin','num')},'stream_edits':{k:sum(x['stream_edits'][k] for x in z) for k in ('han','latin','num')}}
(d/'three-engine-paired-summary.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'mandarin':{k:v for k,v in out['mandarin'].items() if k!='paired'},'mixed':{k:v for k,v in out['mixed'].items() if k!='paired'}},ensure_ascii=False))
