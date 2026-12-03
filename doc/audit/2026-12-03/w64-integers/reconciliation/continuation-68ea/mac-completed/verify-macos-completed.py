#!/usr/bin/env python3
"""Audit retained macOS compiler artifacts; never executes the compiler."""
import argparse,ast,collections,hashlib,json,pathlib,re,subprocess,zipfile
p=argparse.ArgumentParser();p.add_argument('--directory',type=pathlib.Path,required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
head='d42044089a6b8bebc420cdc2eb4a7f6fe26cf385';tree='50332b29b07e97d3fb745a96b21e63cff1894ad8'
sha=lambda b:hashlib.sha256(b).hexdigest()
def git(*args):return subprocess.check_output(['git','-C',str(a.repo),*args])
assert git('rev-parse',head+'^{tree}').decode().strip()==tree
parents=git('show','-s','--format=%P',head).decode().split();assert parents==['81627adeed23d4f65bbe4de2fd6b3b76e74d815f','68ea90ee35ea307e9a7d95fd6a3e03864f769403']
archives={};verified_records=collections.Counter();excluded_records=set()
for identity in (15769465542,15769992054,15770831822):
 meta=json.loads((a.directory/f'artifact-{identity}-metadata.json').read_text());data=(a.directory/f'artifact-{identity}.zip').read_bytes()
 assert sha(data)==meta['digest'].removeprefix('sha256:') and len(data)==meta['size_in_bytes']
 z=zipfile.ZipFile(a.directory/f'artifact-{identity}.zip');assert len(z.namelist())==len(set(z.namelist()));assert z.testzip() is None
 archives[identity]={'zip':z,'meta':meta,'sha256':sha(data),'bytes':len(data),'members':len(z.namelist())}
def walk_records(z,prefix,value):
 if isinstance(value,dict):
  if {'path','bytes','sha256'}<=value.keys():
   path=value['path'];member=prefix+path
   if member in z.namelist():
    data=z.read(member);assert len(data)==value['bytes'] and sha(data)==value['sha256'],member;verified_records[prefix]+=1
   else:excluded_records.add(path)
  for child in value.values():walk_records(z,prefix,child)
 elif isinstance(value,list):
  for child in value:walk_records(z,prefix,child)
def source(d):
 assert d['revision']==head and d['dirty'] is False and d['changedPaths']==[]
 assert d['sha256']=='852b9cf9a04c8cfa3bfa74f59dc221e096176c3f194c6a804fee32fc9daf6336'
library=archives[15769992054]['zip'];sr=json.loads(library.read('source/qualification.json'));ar=json.loads(library.read('a68-source/qualification.json'))
for prefix,d in [('source/',sr),('a68-source/',ar)]:
 assert d['passed'] and d['status']=='passed';source(d['sourceCheckout']);walk_records(library,prefix,d)
 assert all(c['passed'] and not c['errors'] for c in d['cells'])
 assert all(c['exitCode']==0 and not c.get('timedOut',False) for c in d['commands'])
assert sr['summary']=={'candidate':{'cells':90,'passed':90,'failed':0},'comparisons':{'checks':37,'passed':37,'failed':0}}
assert len(sr['cells'])==90 and len(sr['comparisons'])==37 and all(c['passed'] for c in sr['comparisons'])
source_record=re.compile(rb" mes 4,(-?\d+),('(?:[^'\\]|\\.)*')")
debug_record=re.compile(rb" mes 13,('(?:[^'\\]|\\.)*'),(100|132),0")
def source_from_bytes(data):
 matches=[source_record.fullmatch(line) for line in data.splitlines()];matches=[m for m in matches if m];assert len(matches)==1
 raw=ast.literal_eval('b'+matches[0][2].decode('ascii'));assert raw.endswith(b'\0') and b'\0' not in raw[:-1]
 return {'file':raw[:-1].decode(),'lines':int(matches[0][1])}
pairs={}
for c in sr['cells']:
 decoded=library.read('source/'+c['decoded']['path']);assert source_from_bytes(decoded)==c['actualSource']==c['expectedSource']
 assert decoded.splitlines()[0]==(' mes 2,'+c['model'][0]+','+c['model'][1]).encode()
 if c['fixture']!='raw':pairs.setdefault((c['fixture'],c['model'],c['mode']),[]).append(c)
assert len(pairs)==36
for (fixture,model,mode),cells in pairs.items():
 assert len(cells)==2
 if mode!='debug':assert library.read('source/'+cells[0]['output']['path'])==library.read('source/'+cells[1]['output']['path'])
 else:
  rows=[]
  for c in cells:
   lines=library.read('source/'+c['decoded']['path']).splitlines();rows.append([line for line in lines if not (debug_record.fullmatch(line) and debug_record.fullmatch(line)[2]==b'100')])
  assert rows[0]==rows[1]
assert ar['summary']=={'expectedMembers':42,'members':42,'passed':42,'failed':0}
assert len(ar['cells'])==42 and all(c['expectedSource']['file']==c['actualSource']['file'] for c in ar['cells'])
for c in ar['cells']:assert source_from_bytes(library.read('a68-source/'+c['decoded']['path']))==c['actualSource']
inv=json.loads(library.read('a68-source/source-inventory.json'));source(inv)
assert sha(json.dumps(inv['files'],sort_keys=True,separators=(',',':')).encode())==inv['sha256']
git_entries={}
for raw in git('ls-tree','-r','-z',head).split(b'\0'):
 if not raw:continue
 info,path=raw.split(b'\t',1);mode,kind,oid=info.split();assert kind==b'blob';git_entries[path.decode()]=(mode.decode(),oid.decode())
assert set(git_entries)=={f['path'] for f in inv['files']}
batch=subprocess.Popen(['git','-C',str(a.repo),'cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE);cache={};source_counts=collections.Counter()
for f in inv['files']:
 mode,oid=git_entries[f['path']]
 if oid not in cache:
  batch.stdin.write((oid+'\n').encode());batch.stdin.flush();h=batch.stdout.readline().split();assert h[0].decode()==oid and h[1]==b'blob';data=batch.stdout.read(int(h[2]));assert batch.stdout.read(1)==b'\n';cache[oid]=data
 data=cache[oid]
 if f['type']=='file':assert len(data)==f['bytes'] and sha(data)==f['sha256'] and int(mode[-3:],8)==f['mode'];source_counts['files']+=1
 else:assert f['type']=='symlink' and mode=='120000' and data.decode()==f['target'];source_counts['symlinkTargets']+=1
batch.stdin.close();assert batch.wait()==0
for c in ar['cells']:
 data=cache[git_entries[c['source']['path']][1]];assert len(data)==c['source']['bytes'] and sha(data)==c['source']['sha256']
opt=archives[15770831822]['zip'];o=json.loads(opt.read('qualification.json'));source(o['sourceCheckout']);assert o['status']=='passed';walk_records(opt,'',o)
payload=bytes.fromhex(o['payloadHex']);assert payload==b'ACK\0\n\r\x1a\r\n\xffEND\0'
header=bytes((173,0,159,122,122,122,255));data_sym=bytes((244,127))+b'payload';proc_sym=bytes((249,125))+b'probe'
exports=[bytes((159,128))+x+y+bytes((255,)) for x,y in [(data_sym,proc_sym),(proc_sym,data_sym)]]
assert len(o['cells'])==4 and len(o['negativeControls'])==2
for c in o['cells']:
 assert c['status']=='passed' and c['byteIdentityExceptExportMessage'] and c['decoderEncoderRoundtrip'];plain=opt.read(c['ordinary']['path']);lib=opt.read(c['library']['path']);assert plain.count(payload)==lib.count(payload)==1 and plain.startswith(header) and lib.startswith(header)
 matched=[x for x in exports if lib[len(header):].startswith(x)];assert len(matched)==1;assert lib[:len(header)]+lib[len(header)+len(matched[0]):]==plain
 for ref in [c['ordinary'],c['library']]:assert opt.read(ref['path'].removesuffix('.m')+'.roundtrip.k')==opt.read(ref['path'])
for c in o['negativeControls']:
 assert c['status']=='rejected-as-required' and c['decoderExitCode']==c['reencoderExitCode']==0;assert opt.read(c['artifact']['path']).count(payload)!=1
assert all(c['exitCode']==0 for c in o['commands'])
mips=archives[15769465542]['zip'];m=json.loads(mips.read('qualification.json'));assert m['passed'] and m['sourceRevision']==head and m['sourceTree']==tree and m['sourceDirty'] is False
assert m['summary']=={'controls':12,'passed':12,'failed':0};assert sha(mips.read('generator.lua'))==m['generator']['sha256']==sha(cache[git_entries['mach/mips/as/mktables.lua'][1]])
for label,fixture in m['fixtures'].items():
 assert fixture['passed'] and len(fixture['cases'])==6;assert sha(mips.read(label+'/instructions.dat'))==fixture['inputSha256'];reference={}
 for c in fixture['cases']:
  assert c['passed'] and not c['errors'] and c['exitCode']==0
  for name,ref in c['files'].items():
   data=mips.read(label+'/'+c['mode']+'/'+name);assert len(data)==ref['bytes'] and sha(data)==ref['sha256'];verified_records['mips/']+=1
   if name not in reference:reference[name]=data
   assert data==reference[name]
  for stream in ['stdout','stderr']:assert sha(mips.read(label+'/'+c['mode']+'/'+stream+'.log'))==c[stream+'Sha256'];verified_records['mips/']+=1
result={'schemaVersion':1,'status':'passed','runId':47175863337,'attempt':2,'macJobId':144561867921,'qualifiedHead':head,'qualifiedTree':tree,'parents':parents,'sourceInventory':{'sha256':inv['sha256'],'entries':len(inv['files']),**source_counts},'artifacts':[{k:v for k,v in item.items() if k!='zip' and k!='meta'}|{'id':identity} for identity,item in archives.items()],'checks':{'cSourceCells':90,'cSourceComparisonRecords':37,'cSourceArtifactPairsRecomputed':36,'algolSourceMembers':42,'optimizerPaths':4,'optimizerNegativeControls':2,'mipsTableControls':12},'rehashRecords':dict(verified_records),'recordsWithoutArchiveMember':sorted(excluded_records),'limits':['This is an audit of retained compiler-host artifacts and completed workflow steps, not a new compiler execution.','Compiler executable and staged archive hash declarations cannot be independently rehashed because those binaries are not retained in the Mac ZIP; the tool-stability comparison remains receipt-bound.','The reports contain no explicit host architecture; no Apple Silicon or additional Intel host qualification is inferred from /opt/homebrew or runner paths.','This qualifies 68ea90ee composed with main81627ade only; newer main7938d152 (#148) and repair#150 require fresh combined-source qualification.']}
a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ['nonRetainedAbsolutePaths','artifacts']},indent=2))
