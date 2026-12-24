import urllib.request as u,re,json,hashlib,io,sys,wave
from pathlib import Path
import soundfile as sf
D=Path(sys.argv[1]).resolve();assert D==Path(__file__).resolve().parents[2]/"data"/"workspace"/"natural-meeting-20261225" and D.is_dir();base='https://huggingface.co/datasets/AISHELL/AISHELL-4/resolve/c059452/test/'
name='S_R004S02C01';limit=6*1024*1024
with u.urlopen(base+'TextGrid/'+name+'.TextGrid',timeout=20) as r: ann=r.read(200000)
text=ann.decode('utf8');rows=[]
for ti,part in enumerate(re.split(r'(?m)^\s*item \[\d+\]:',text)[1:]):
 for start,end,txt in re.findall(r'intervals \[\d+\]:\s*xmin = ([\d.]+)\s*xmax = ([\d.]+)\s*text = "(.*?)"',part,re.S):
  if re.search(r'[\u3400-\u9fff]',txt):rows.append((ti,float(start),float(end),txt))
# Fixed first seven eligible natural consecutive speech intervals after initial 8s,
# chosen from publication annotations before model execution.
selected=[x for x in sorted(rows,key=lambda x:x[1]) if 8<=x[1]<23.1 and 1.0<=x[2]-x[1]<=12 and not re.search(r'[<>\[\]]',x[3])][:7]
a,b=selected[0][1],selected[-1][2];assert len(selected)==7 and len({x[0] for x in selected})==5 and b<30
within=[x for x in rows if max(a,x[1])<min(b,x[2])];assert set(within)==set(selected), 'incomplete annotated speech'
assert all(x[2]<=y[1] for x,y in zip(selected,selected[1:]));print('frozen',len(selected),len({x[0] for x in selected}),a,b)
# Verified bounded prefix, assert server actually supplies only requested bytes.
with u.urlopen(u.Request(base+'wav/'+name+'.flac',headers={'Range':f'bytes=0-{limit-1}'}),timeout=30) as r:
 assert r.status==206 and r.headers['Content-Range'].startswith(f'bytes 0-{limit-1}/')
 raw=r.read(limit+1);assert len(raw)==limit
with sf.SoundFile(io.BytesIO(raw)) as f:
 assert f.samplerate==16000 and f.channels==8 and f.subtype=='PCM_16'
 # Decode from the ORIGINAL prefix only. Exact requested clip fully returned.
 arr=f.read(frames=int(b*16000)+2,dtype='int16',always_2d=True);assert arr.shape==(int(b*16000)+2,8),arr.shape
pcm=arr[round(a*16000):round(b*16000),0].astype('<i2').tobytes();wav=D/'original-channel0-excerpt.wav'
with wave.open(str(wav),'wb') as w:w.setparams((1,2,16000,len(pcm)//2,'NONE',''));w.writeframes(pcm)
sha=lambda x:hashlib.sha256(x).hexdigest()
assert sha(raw)=="d47788d414f4c2e1933af2e76f5205c135da73169d50813347d37d40b55b43e3" and sha(ann)=="a73c7cf0f6a42548431bd184de50c7f9a16a7c9029d1bdeee0750718770eaee4" and sha(pcm)=="46e3490825d73c29008b32c74c45451b633ca64ce1c89676e4cdb8a1793273d5"
# No captures, added effects, mix, gain, silence, or resampling. Internal local
# truth file (ignored data workspace) not included in published evidence.
meta={'dataset':'AISHELL-4','license':'CC BY-SA 4.0 (original OpenSLR SLR111)','revision':'c059452','source_record':name,'prefix_range':[0,limit-1],'prefix_sha256':sha(raw),'textgrid_sha256':sha(ann),'decoded_frames':len(arr),'original_channels':8,'selected_channel':0,'start_seconds':a,'end_seconds':b,'pcm_sha256':sha(pcm),'wav_sha256':sha(wav.read_bytes()),'intervals':[{'start_s':x[1]-a,'end_s':x[2]-a,'speaker_ordinal':x[0],'reference_chars':len(re.findall(r'[\u3400-\u9fff]',x[3]))} for x in selected]}
(D/'manifest.json').write_text(json.dumps(meta,indent=2),encoding='utf8');(D/'private-local-reference.json').write_text(json.dumps([x[3] for x in selected],ensure_ascii=False),encoding='utf8');print('verified',json.dumps(meta,ensure_ascii=True))
