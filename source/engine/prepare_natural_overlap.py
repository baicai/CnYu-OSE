"""Bounded public AISHELL-4 FLAC access. Frame CRCs and sample indices, no
duration-to-byte inference. Original encoded frames are never modified.
Only container STREAMINFO count/checksum is adjusted for subset decoding.
No audio synthesis, mix or audio/transcript publication.
"""
import hashlib,io,json,re,sys,urllib.request as u,wave
from pathlib import Path
import soundfile as sf

ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data'/'workspace'/'natural-overlap-20261225'
BASE='https://huggingface.co/datasets/AISHELL/AISHELL-4/resolve/c059452/test/'
NAME='S_R004S01C01'
TOTAL=239206836
MAX=20_000_000
BS=1152
SR=16000
N=37534528
TARGET=(504.04911726966134,506.2487)
INTERFERER=(503.58391,504.76501089539875)
REF=(30.62762,44.20657)
sha=lambda b:hashlib.sha256(b).hexdigest()
transfer=0; requests=[]; etag=None; cache={}

def get(a,b):
    global transfer,etag
    assert 0<=a<b<=TOTAL and transfer+(b-a)<=MAX
    with u.urlopen(u.Request(BASE+'wav/'+NAME+'.flac',headers={'Range':f'bytes={a}-{b-1}','Accept-Encoding':'identity'}),timeout=25) as r:
        assert r.status==206 and r.headers.get('Content-Range')==f'bytes {a}-{b-1}/{TOTAL}'
        assert int(r.headers['Content-Length'])==b-a
        cur=r.headers.get('ETag')
        if etag is None:etag=cur
        assert cur and cur==etag
        data=r.read(b-a+1)
        assert len(data)==b-a
    transfer+=len(data);requests.append({'range':[a,b-1],'sha256':sha(data),'bytes':len(data)})
    return data

def table(poly,width):
    t=[];mask=(1<<width)-1
    for i in range(256):
        x=i<<(width-8)
        for _ in range(8):x=((x<<1)^poly if x&(1<<(width-1)) else x<<1)&mask
        t.append(x)
    return t
T8=table(7,8);T16=table(0x8005,16)
def crc8(b):
    x=0
    for v in b:x=T8[x^v]
    return x
def crc16(b):
    x=0
    for v in b:x=((x<<8)&65535)^T16[(x>>8)^v]
    return x

def header(b,p):
    # fixed blocking, valid official 1152 samples, 16kHz, 8 independent channels, PCM16.
    if p+10>len(b) or b[p:p+2]!=b'\xff\xf8':return None
    c=b[p+2];d=b[p+3]
    if c>>4!=3 or c&15 not in (0,5) or d>>4!=7 or (d>>1)&7 not in (0,4) or d&1:return None
    q=p+4;v=b[q];q+=1
    if v<128:n=v
    else:
        k=0;mask=128
        while v&mask:k+=1;mask>>=1
        if k not in (2,3,4,5,6) or q+k-1>=len(b):return None
        n=v&((1<<(7-k))-1)
        for _ in range(k-1):
            z=b[q];q+=1
            if z&192!=128:return None
            n=(n<<6)|(z&63)
        if n < (1<<(7 if k==2 else 5*k-4)):return None
    if n*BS>=N or crc8(b[p:q])!=b[q]:return None
    return n

def frames(b,off):
    candidates=[]
    for m in re.finditer(b'\xff\xf8',b):
        p=m.start();n=header(b,p)
        if n is not None:candidates.append((n,p))
    found={}
    for i,(n,p) in enumerate(candidates):
        for m,q in candidates[i+1:]:
            if q-p>65536:break
            if m==n+1 and crc16(b[p:q])==0:
                found[n]=off+p;found[m]=off+q;break
    for n,p in found.items():
        if n in cache:assert cache[n]==p
        cache[n]=p
    return found

def seek(n):
    if n in cache:return cache[n]
    lo=8288;hi=TOTAL-131072
    for k in range(22):
        if n in cache:return cache[n]
        lows=[(x,p) for x,p in cache.items() if x<n]
        highs=[(x,p) for x,p in cache.items() if x>n]
        if lows:lo=max(lo,max(lows)[1]-8192)
        if highs:hi=min(hi,min(highs)[1])
        assert lo<=hi
        centre=(lo+hi)//2
        a=max(8288,min(TOTAL-131072,centre-65536))
        b=get(a,a+131072);f=frames(b,a)
        assert len(f)>=2,'no trustworthy frame pair'
        if n in f:return f[n]
        if n<min(f):hi=min(hi,min(f.values())-1)
        elif n>max(f):lo=max(lo,max(f.values())+1)
        else:raise RuntimeError('frame numbering discontinuous')
    raise RuntimeError('bounded search exhausted')

def extract(begin,end,streaminfo):
    a=round(begin*SR);z=round(end*SR)
    first=a//BS;last=(z+BS-1)//BS
    lo=seek(first);hi=seek(last);assert lo<hi
    raw=get(lo,hi);f=frames(raw,lo)
    # Last complete frame ends at validated start of next frame, not in slice.
    tail=last-1;pos=cache[tail]-lo
    assert header(raw,pos)==tail and crc16(raw[pos:])==0
    assert all(k in f for k in range(first,tail+1))
    # FLAC header is a derived container, preserving every original encoded frame.
    s=bytearray(streaminfo);v=int.from_bytes(s[10:18],'big')
    s[10:18]=((v&~((1<<36)-1))|((last-first)*BS)).to_bytes(8,'big')
    s[18:34]=b'\0'*16
    container=b'fLaC'+bytes([0x80,0,0,34])+s+raw
    with sf.SoundFile(io.BytesIO(container)) as dec:
        assert dec.samplerate==SR and dec.channels==8 and dec.subtype=='PCM_16'
        arr=dec.read(frames=(last-first)*BS,dtype='int16',always_2d=True)
        assert arr.shape==((last-first)*BS,8),arr.shape
    pcm=arr[a-first*BS:z-first*BS,0].astype('<i2').tobytes()
    assert len(pcm)==2*(z-a)
    return pcm,{'samples':[a,z],'source_encoded_frames':[first,last-1],'byte_range':[lo,hi-1],'range_sha256':sha(raw),'pcm_sha256':sha(pcm),'sample_count':z-a}

def main():
    assert D.drive.casefold()=='d:' and not D.exists()
    D.mkdir()
    prefix=get(0,65536)
    assert prefix[:4]==b'fLaC' and prefix[4:8]==b'\0\0\0\x22'
    s=prefix[8:42]
    v=int.from_bytes(s[10:18],'big')
    assert int.from_bytes(s[:2],'big')==BS==int.from_bytes(s[2:4],'big') and v>>44==SR and ((v>>41)&7)+1==8 and ((v>>36)&31)+1==16 and v&((1<<36)-1)==N
    # Independent control: range extraction beginning frame 0 equals original prefix decode.
    f=frames(prefix,0);assert f[0]==8288 and 3 in f
    with sf.SoundFile(io.BytesIO(prefix)) as dec:
        ctrl=dec.read(frames=BS*2,dtype='int16',always_2d=True)[:,0].astype('<i2').tobytes()
    got,_=extract(0,BS*2/SR,s);assert got==ctrl
    # Midstream validation: same exact source, reference and independent overlap.
    with u.urlopen(BASE+'TextGrid/'+NAME+'.TextGrid',timeout=20) as r:ann=r.read(1_000_001)
    assert len(ann)<=1_000_000 and sha(ann)=='0cad5eb74526f99cc72e330f83cd59115298c2cadc60eaa71e3102d6d62ec51f'
    rows=[]
    for ti,part in enumerate(re.split(r'(?m)^\s*item \[\d+\]:',ann.decode('utf8'))[1:]):
        for a,b,t in re.findall(r'intervals \[\d+\]:\s*xmin = ([\d.]+)\s*xmax = ([\d.]+)\s*text = "(.*?)"',part,re.S):
            if re.search(r'[\u3400-\u9fff]',t):rows.append((ti,float(a),float(b),t))
    def match(ord,window):
        [row]=[x for x in rows if x[0]==ord and abs(x[1]-window[0])<1e-7 and abs(x[2]-window[1])<1e-7]
        return row
    target=match(0,TARGET);ref=match(0,REF);intr=match(2,INTERFERER)
    assert not any(x!=ref and min(x[2],ref[2])>max(x[1],ref[1]) for x in rows)
    span=(min(TARGET[0],INTERFERER[0]),max(TARGET[1],INTERFERER[1]))
    assert set(x for x in rows if min(x[2],span[1])>max(x[1],span[0]))=={target,intr}
    refpcm,refmeta=extract(REF[0],REF[0]+3,s)
    pcm,meta=extract(*span,s)
    for name,buf in [('reference.wav',refpcm),('overlap.wav',pcm)]:
        with wave.open(str(D/name),'wb') as w:w.setparams((1,2,SR,len(buf)//2,'NONE',''));w.writeframes(buf)
    data={'dataset':'AISHELL-4 OpenSLR111 CC BY-SA4.0','revision':'c059452','source_record':NAME,'source_bytes':TOTAL,'etag':etag,'network_audio_bytes':transfer,'annotation_bytes':len(ann),'annotation_sha256':sha(ann),'reference_ordinal':0,'interferer_ordinal':2,'reference':refmeta,'overlap':meta,'target_label_seconds':TARGET,'interferer_label_seconds':INTERFERER,'reference_label_seconds':REF,'overlap_seconds':min(TARGET[1],INTERFERER[1])-max(TARGET[0],INTERFERER[0]),'selected_channel':0,'source_channels':8,'range_requests':requests,'initial_prefix_control_equal':True,'target_chars':len(re.findall(r'[\u3400-\u9fff]',target[3])),'interferer_chars':len(re.findall(r'[\u3400-\u9fff]',intr[3]))}
    assert transfer+len(ann)<=MAX
    (D/'manifest.json').write_text(json.dumps(data,indent=2),encoding='utf8')
    (D/'private-local-reference.json').write_text(json.dumps({'target':target[3],'interferer':intr[3]},ensure_ascii=False),encoding='utf8')
    print(json.dumps({k:v for k,v in data.items() if k!='range_requests'},ensure_ascii=True))
if __name__=='__main__':main()
