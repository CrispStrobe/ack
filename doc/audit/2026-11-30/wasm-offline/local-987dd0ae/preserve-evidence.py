from pathlib import Path
import gzip,hashlib,json,shutil,zipfile
ROOT=Path('/tmp/ack-wasm-continuation-ce4696')
BASE=ROOT/'.obj/wasm'
OUT=BASE/'evidence-987dd0ae'
OUT.mkdir(exist_ok=True)
inputs=[]
def sha(data):return hashlib.sha256(data).hexdigest()
def preserve(src,relative,compress=False):
    data=Path(src).read_bytes();dest=OUT/relative;dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(gzip.compress(data,compresslevel=9,mtime=0) if compress else data)
    inputs.append({'source':str(Path(src).relative_to(ROOT)),'path':relative,'sourceBytes':len(data),'sourceSha256':sha(data),'encoding':'gzip' if compress else 'identity'})
    return data
preserve(BASE/'build-receipt.json','build-receipt.json.gz',True)
preserve(BASE/'package/manifest.json','package-manifest.json')
preserve(BASE/'ack-wasm-cpm.zip','ack-wasm-cpm.zip')
api=json.loads(preserve(BASE/'check/qualification.json','core/qualification.json.gz',True))
preserve(BASE/'check/cases.json','core/cases.json')
artifacts={}
def retain_artifact(root,entry,name):
    rel=Path(entry['path']);assert not rel.is_absolute() and '..' not in rel.parts
    data=(root/rel).read_bytes();assert len(data)==entry['bytes'] and sha(data)==entry['sha256'],name
    assert name not in artifacts
    artifacts[name]=data
for cell in api['nativeCells']:retain_artifact(BASE/'check',cell['artifact'],'core/'+cell['artifact']['path'])
for engine,result in api['engines'].items():
    for cell in result['cells']:retain_artifact(BASE/'check',cell['artifact'],'core/'+cell['artifact']['path'])
for suite in ('embedding','offline'):
    for browser in ('chromium','firefox','webkit'):
        r=json.loads(preserve(BASE/suite/browser/'qualification.json',f'{suite}/{browser}/qualification.json.gz',True))
        for cell in r['downloads']:retain_artifact(BASE/suite/browser,cell['artifact'],f'{suite}/{browser}/'+cell['artifact']['path'])
        p=BASE/(suite+'-'+browser+'.log')
        if p.exists():preserve(p,f'{suite}/{browser}/qualification.log.gz',True)
pascal=json.loads(preserve(BASE/'pascal-host/qualification.json','pascal-host/qualification.json.gz',True))
for cell in pascal['cases']:
    if cell.get('artifact'):retain_artifact(BASE/'pascal-host',cell['artifact'],'pascal-host/'+cell['artifact']['path'])
for src,dest in ((ROOT/'.obj/wasm-build.log','build.log.gz'),(BASE/'qualification.log','core/qualification.log.gz')):
    if src.exists():preserve(src,dest,True)
for p in sorted((BASE/'offline-framework').rglob('*')):
    if p.is_file():
        dest='framework-diagnosis/'+p.relative_to(BASE/'offline-framework').as_posix()
        preserve(p,dest+'.gz' if p.suffix=='.log' else dest,p.suffix=='.log')
with zipfile.ZipFile(OUT/'compiled-artifacts.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name,data in sorted(artifacts.items()):
        i=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));i.create_system=3;i.external_attr=0o100644<<16;i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,data,compresslevel=9)
(OUT/'compiled-artifacts-inventory.json').write_text(json.dumps({'files':[{'path':name,'bytes':len(data),'sha256':sha(data)} for name,data in sorted(artifacts.items())]},sort_keys=True,indent=2)+'\n')
(OUT/'preserved-inputs.json').write_text(json.dumps({'files':inputs},sort_keys=True,indent=2)+'\n')
shutil.copyfile(__file__,OUT/'preserve-evidence.py')
print(json.dumps({'status':'snapshot-complete','output':str(OUT),'inputs':len(inputs),'compiledArtifacts':len(artifacts),'archiveBytes':(OUT/'compiled-artifacts.zip').stat().st_size}))
