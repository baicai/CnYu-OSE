import hashlib,json,os,shutil,stat,zipfile
from pathlib import Path,PurePosixPath
d=Path(__file__).resolve().parent
if d.drive and d.drive.casefold()!='d:':raise ValueError('OSE research output must resolve to D drive')
manifest=json.loads((d/'download-manifest.json').read_text(encoding='utf-8-sig'))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def checked_extract(zpath,out,kind):
    if out.exists():raise RuntimeError('destination already exists: '+str(out))
    with zipfile.ZipFile(zpath) as z:
        entries=z.infolist();seen=set()
        if len(entries)>1000 or sum(i.file_size for i in entries)>200_000_000:raise RuntimeError('archive budget exceeded')
        selected=[]
        for i in entries:
            pp=PurePosixPath(i.filename);mode=(i.external_attr>>16)&0xFFFF
            if pp.is_absolute() or not pp.parts or any(p in ('.','..','') or ':' in p or '\\' in p or p.rstrip(' .')!=p for p in pp.parts) or stat.S_ISLNK(mode):
                raise RuntimeError('unsafe entry: '+i.filename)
            if any(p.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))} for p in pp.parts):raise RuntimeError('reserved path')
            if not i.is_dir() and stat.S_IFMT(mode) not in (0,stat.S_IFREG):raise RuntimeError('nonregular file')
            key='/'.join(pp.parts).casefold()
            if key in seen:raise RuntimeError('duplicate name')
            seen.add(key)
            if kind=='model':
                if pp.parts[0]!='vosk-model-small-cn-0.22':raise RuntimeError('unexpected model top-level')
                if not i.is_dir():selected.append((i,pp))
            else:
                # only verified official native runtime and distribution license/metadata; no installation.
                if not i.is_dir() and ((pp.parts[0]=='vosk' and pp.suffix.lower()=='.dll') or(pp.parts[0]=='vosk-0.3.45.dist-info' and pp.name in ('METADATA','LICENSE','COPYING','WHEEL','RECORD'))):selected.append((i,pp))
        if not selected:raise RuntimeError('nothing selected')
        out.mkdir()
        records=[]
        for i,pp in selected:
            dest=out.joinpath(*pp.parts)
            if not dest.resolve().is_relative_to(out.resolve()):raise RuntimeError('path escapes')
            dest.parent.mkdir(parents=True,exist_ok=True)
            with z.open(i) as src,dest.open('xb') as dst:shutil.copyfileobj(src,dst,1024*1024)
            if dest.stat().st_size!=i.file_size:raise RuntimeError('size drift')
            records.append({'path':str(dest.relative_to(d)),'size':i.file_size,'sha256':sha(dest)})
        return records
model=next(x for x in manifest if x['name'].endswith('.zip'));wheel=next(x for x in manifest if x['name'].endswith('.whl'))
for x in manifest:
    p=d/x['name'];assert p.stat().st_size==x['size'];assert sha(p)==x['localSha256']
    if x['publishedSha256']:assert sha(p)==x['publishedSha256']
records=checked_extract(d/model['name'],d/'model','model')+checked_extract(d/wheel['name'],d/'native-runtime','wheel')
assert (d/'model'/'vosk-model-small-cn-0.22'/'am'/'final.mdl').is_file()
assert (d/'model'/'vosk-model-small-cn-0.22'/'conf'/'model.conf').is_file()
assert (d/'native-runtime'/'vosk'/'libvosk.dll').is_file()
(d/'extracted-manifest.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
print(json.dumps({'files':len(records),'extracted_bytes':sum(r['size'] for r in records),'runtime':[r['path'] for r in records if 'native-runtime' in r['path']]},ensure_ascii=False))
