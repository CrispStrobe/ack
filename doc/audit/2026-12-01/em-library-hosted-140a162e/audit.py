import base64,collections,hashlib,io,json,pathlib,subprocess,tarfile,zipfile,datetime,gzip,argparse,sys
parser=argparse.ArgumentParser(description='Independently audit the exact PR 105 Wasm CI artifact and source tree.')
parser.add_argument('--artifact',type=pathlib.Path,default=pathlib.Path(__file__).with_name('artifact.zip'))
parser.add_argument('--output',type=pathlib.Path,default=pathlib.Path(__file__).parent)
parser.add_argument('--repository',type=pathlib.Path,required=True,help='Any local ACK Git repository containing the pinned source commit')
args=parser.parse_args()
OUT=args.output.resolve();OUT.mkdir(parents=True,exist_ok=True)
REPO=str(args.repository.resolve())
ARTIFACT=args.artifact.resolve()
REV='140a162e226b9deb968a0846d9f609d5a2609536'
def digest(data):return hashlib.sha256(data).hexdigest()
def inv_hash(rows):return digest(json.dumps(rows,sort_keys=True,separators=(',',':')).encode())
def info(data):return {'bytes':len(data),'sha256':digest(data)}
def require(ok,message):
 if not ok: raise RuntimeError(message)
def safe(name):
 p=pathlib.PurePosixPath(name)
 return bool(name) and not p.is_absolute() and '..' not in p.parts and '\\' not in name and str(p)==name.rstrip('/')
def audit_additional_retained_evidence(z, report, manifest):
 import ast,functools,re
 retained=[]
 @functools.lru_cache(maxsize=None)
 def git_bytes(name):
  require(safe(name),'unsafe source path')
  return subprocess.check_output(['git','-C',REPO,'show',REV+':'+name])
 def literal(node):
  if isinstance(node,ast.Constant):return node.value
  if isinstance(node,(ast.Tuple,ast.List)):return [literal(v) for v in node.elts]
  if isinstance(node,ast.BinOp):
   left,right=literal(node.left),literal(node.right)
   if isinstance(node.op,ast.Add):return left+right
   if isinstance(node.op,ast.Mult):return left*right
  raise RuntimeError('unsupported pinned test literal: '+ast.dump(node))
 harness=git_bytes('scripts/test-occam-runtime.py');tree=ast.parse(harness)
 assignments={n.targets[0].id:n.value for n in ast.walk(tree) if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('cases','negative_sources')}
 fixtures={n:(s,i,o) for n,s,i,o in literal(assignments['cases'])}
 negative={n:(t,d) for n,t,d in literal(assignments['negative_sources'])}
 clock=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id=='cases' and n.func.attr=='append']
 require(len(clock)==1,'pinned clock fixture changed')
 clock_name,clock_source,clock_input,clock_output=literal(clock[0].args[0])
 primary=json.loads(z.read('wasm/check/qualification.json'))
 stages={r['path']:r for r in primary['nativeToolchain']['files']}
 occam=[]
 for target in ('em22','em24','em44','emvm','linux386','linux68k','linuxmips','linuxppc'):
  root='wasm/occam-runtime/'+target+'/'
  d=json.loads(z.read(root+'qualification.json'))
  require(d['revision']==REV and d['worktree_dirty'] is False,'Occam source identity mismatch')
  for name,value in d['source_sha256'].items():require(digest(git_bytes(name))==value,'Occam source hash mismatch '+name)
  for name,value in d['stage_sha256'].items():require(stages[name]['sha256']==value,'Occam native stage mismatch '+name)
  local=dict(fixtures)
  if target=='emvm':local[clock_name]=(clock_source,clock_input,clock_output)
  expected={(name,opt,'execution') for name in [*local,'alt-input-nonblock-False','alt-input-nonblock-True','terminal'] for opt in (0,1)}
  expected|={(name,opt,'runtime-rejection') for name in ('bounds','deadlock') for opt in (0,1)}
  expected|={(name,opt,'compile-rejection') for name in negative for opt in (0,1)}
  special={'linux68k':('range-abi-negative-','range-check-abi','tests/occam/range-abi.e'),'linuxppc':('narrow-store-negative-','narrow-store','tests/ppc/narrow-store.e')}.get(target)
  if special:expected|={(special[0]+str(wrong),opt,special[1]) for wrong in (0,1) for opt in (0,1)}
  keys=[(r['case'],r['optimization'],r['kind']) for r in d['results']]
  require(len(keys)==len(set(keys)) and set(keys)==expected,'Occam row membership mismatch '+target)
  counts=collections.Counter();records=[]
  for row in d['results']:
   name,opt,kind=row['case'],row['optimization'],row['kind'];counts[kind]+=1
   entry={'target':target,'case':name,'optimization':opt,'kind':kind,'status':'passed-retained-fields'}
   if kind=='compile-rejection':
    text,diagnostic=negative[name];data=z.read(root+'reject-'+name+'.ocm')
    require(data==text.encode() and row['source_sha256']==digest(data),'Occam negative source mismatch')
    require(0<row['returncode']<128 and row['diagnostic']==diagnostic.decode(),'Occam rejection exit/label mismatch')
    entry.update(returncode=row['returncode'],diagnosticLabel=row['diagnostic'],actualStderrRetained=False)
   else:
    source=row['source'];require(digest(git_bytes(source))==row['source_sha256'],'Occam fixture source mismatch')
    binary_name='alt-input' if name.startswith('alt-input-nonblock-') else name
    binary_path=root+binary_name+'-O'+str(opt)+'.exe'
    data=z.read(binary_path);require(info(data)=={'bytes':row['binary_bytes'],'sha256':row['binary_sha256']},'Occam program hash mismatch')
    retained.append({'archivePath':binary_path,**info(data),'scope':'occam-row','case':name,'optimization':opt})
    output=bytes.fromhex(row['stdout_hex'])
    if kind=='execution':
     require(row['returncode']==0,'Occam successful fixture returned nonzero')
     if name in local:
      expected_source,input_data,expected_output=local[name]
      require(source==expected_source and row['input_sha256']==digest(input_data),'Occam source/input mismatch')
     elif name.startswith('alt-input-nonblock-'):
      expected_output=b'ready\n';require(source=='tests/occam/alt-input.ocm' and row['descriptor_flags_preserved'] is True,'Occam descriptor observation mismatch')
     elif name=='terminal':
      expected_output=b'Q\r\n';require(source=='tests/occam/terminal.ocm' and row['raw_and_text_verified'] is True,'Occam terminal observation mismatch')
     else:raise RuntimeError('unknown Occam execution fixture')
     require(output==expected_output,'Occam output differs from pinned expected literal')
     entry.update(returncode=0,expectedOutputHex=expected_output.hex(),actualOutputHex=row['stdout_hex'])
    elif kind=='runtime-rejection':
     diagnostic={'bounds':'array bound error','deadlock':'DEADLOCK'}[name]
     require(source=='tests/occam/'+name+'.ocm' and row['returncode'] in (-6,134) and row['diagnostic']==diagnostic and output==b'','Occam runtime rejection mismatch')
     entry.update(returncode=row['returncode'],diagnosticLabel=row['diagnostic'],actualStderrRetained=False)
    else:
     wrong=int(name.removeprefix(special[0]));expected_code=71 if wrong else 0
     require(source==special[2] and row['negative_control']==bool(wrong) and row['returncode']==row['expected_returncode']==expected_code and output==b'','Occam ABI/narrow-store oracle mismatch')
     entry.update(returncode=row['returncode'],expectedReturncode=expected_code)
    if target in ('em22','em24','em44'):
     log_path=root+row['interpreter_log'];log=z.read(log_path)
     require(digest(log)==row['interpreter_log_sha256'],'Occam interpreter log hash mismatch')
     warnings=[int(x) for x in re.findall(rb'^\(Warning (\d+),',log,re.M)]
     allowed={5,43,64,71,72,93,94}
     require(warnings==row['interpreter_warnings'] and row['allowed_warnings']==sorted(allowed),'Occam warning record mismatch')
     if kind!='runtime-rejection':require(set(warnings)<=allowed,'Occam unexpected warning')
     retained.append({'archivePath':log_path,**info(log),'scope':'occam-interpreter-log'})
     entry['interpreterLogVerified']=True
   records.append(entry)
  occam.append({'target':target,'status':'passed-retained-fields','rows':len(records),'kinds':dict(counts),'checks':records,'sourceFilesVerified':len(d['source_sha256']),'nativeInventoryEntriesBound':len(d['stage_sha256'])})
 report['occamRowAudit']={'status':'passed-retained-fields','harnessSha256':digest(harness),'rows':sum(r['rows'] for r in occam),'targets':occam,'limits':['Actual stderr is absent from these Occam receipts: negative diagnostic labels and exit conditions are checked, but diagnostic-byte matching cannot be independently replayed.','Terminal modes and descriptor preservation are retained as checked boolean observations, not the underlying termios/descriptor snapshots.','The file-roundtrip harness deletes its output after checking it, so that file content cannot be rehashed from this artifact.']}
 # The public CP/M compiler contract retains native plus Node/Chromium programs.
 public_root='wasm/check/';native={(r['id'],r['optimize']):r for r in primary['nativeCells']};public_records=[];groups={}
 fixture_map={r['id']:r for r in primary['fixtures']}
 for group,cells in {'native':primary['nativeCells'],**{k:v['cells'] for k,v in primary['engines'].items()}}.items():
  keys=[(r['id'],r['optimize']) for r in cells];require(len(keys)==len(set(keys)) and set(keys)==set(native),'public compiler cells differ')
  for cell in cells:
   a=cell['artifact'];data=z.read(public_root+a['path']);require(info(data)=={k:a[k] for k in ('bytes','sha256')},'public compiler artifact mismatch')
   if group!='native':require(cell['nativeByteIdentity'] is True and data==z.read(public_root+native[(cell['id'],cell['optimize'])]['artifact']['path']),'public compiler native bytes differ')
   run=cell['run'];expected=fixture_map[cell['id']]['expectedOutput'];require(run['status']=='passed' and not run['timedOut'] and run['exitCode']==run['expectedExitCode']==0 and run['stdout'].replace('\r\n','\n')==run['normalizedOutput']==run['expectedOutput']==expected and not run['stderr'],'public compiler execution record mismatch')
   public_records.append(a);retained.append({'archivePath':public_root+a['path'],**a,'scope':'public-compiler-contract'})
  groups[group]={'artifacts':len(cells),'nativeByteMatches':len(cells) if group!='native' else 0,'executionReceiptsVerified':len(cells)}
 require(primary['retainedArtifacts']=={'fileCount':len(public_records),'sha256':inv_hash(sorted(public_records,key=lambda r:r['path']))},'public compiler retained inventory mismatch')
 report['publicContractArtifactAudit']={'status':'passed','retainedArtifactCount':len(public_records),'groups':groups}
 editors=[]
 for engine in ('chromium','firefox','webkit'):
  root='wasm/target-editor/'+engine+'/';oracle_root='wasm/targets/'+engine+'/'
  d=json.loads(z.read(root+'qualification.json'));oracle_bytes=z.read(oracle_root+'qualification.json');oracle=json.loads(oracle_bytes)
  require(digest(oracle_bytes)==d['nativeQualification']['sha256'],'editor native qualification mismatch')
  names=[]
  for download in d['downloads']:
   a=download['artifact'];names.append(a['path']);data=z.read(root+a['path']);require(info(data)=={k:a[k] for k in ('bytes','sha256')},'editor download hash mismatch')
   reference=[r for r in oracle['nativeCells'] if (r['target'],r['language'],r['id'],r['optimize'])==(download['target'],download['language'],download['fixture'],download['optimize'])]
   require(len(reference)==1 and reference[0]['artifact']==download['nativeArtifact'],'editor selected wrong native oracle')
   require(download['nativeByteIdentity'] is True and data==z.read(oracle_root+download['nativeArtifact']['path']),'editor download/native bytes differ')
   retained.append({'archivePath':root+a['path'],**a,'scope':'target-editor'})
  require(len(names)==len(set(names))==63,'editor download membership mismatch')
  editors.append({'engine':engine,'status':'passed','downloadedArtifacts':len(names),'nativeByteComparisons':len(names),'nativeQualificationSha256':digest(oracle_bytes)})
 report['targetEditorArtifactAudit']={'status':'passed','downloadedArtifacts':sum(r['downloadedArtifacts'] for r in editors),'engines':editors}
 raw=json.dumps(sorted(retained,key=lambda r:(r['archivePath'],r.get('case',''))),sort_keys=True,indent=2).encode()+b'\n'
 with gzip.GzipFile(filename=str(OUT/'additional-artifact-inventory.json.gz'),mode='wb',mtime=0) as f:f.write(raw)
 report['additionalArtifactInventory']={'path':'additional-artifact-inventory.json.gz','records':len(retained),**info(raw)}

report={'schemaVersion':1,'status':'running','auditedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'runId':46721233919,'artifactId':15536584857,'expectedRevision':REV,'checks':[],'limitations':['Verifies downloaded bytes and retained CI evidence; does not rerun compiler or browser execution.','This qualification is specific to PR #105 gate source 140a162e; PR #108 and later combined source need their own qualification.','macOS/native and final integration gate status are tracked separately.']}
try:
 artifact=ARTIFACT.read_bytes()
 report['artifact']=info(artifact)
 require(report['artifact']=={'bytes':194732400,'sha256':'d6af804a219fa71503f43c395c148c9f4f0c896d8e3585c9b9ae57ac53cd1b24'},'download differs from GitHub artifact metadata')
 del artifact
 with zipfile.ZipFile(ARTIFACT) as z:
  names=z.namelist(); require(len(names)==len(set(names)),'outer duplicate names'); require(all(safe(n) for n in names),'unsafe outer path'); require(z.testzip() is None,'outer CRC error')
  report['outerArchive']={'entries':len(names),'expandedBytes':sum(i.file_size for i in z.infolist()),'duplicateNames':0,'crcPassed':True}
  def audit_package(prefix,zip_name,receipt_name):
   body=z.read(zip_name);receipt=json.loads(z.read(receipt_name));require(info(body)=={k:receipt['archive'][k] for k in ['bytes','sha256']},'nested archive receipt mismatch')
   with zipfile.ZipFile(io.BytesIO(body)) as p:
    pn=p.namelist();require(len(pn)==len(set(pn)) and all(safe(n) and '/' not in n for n in pn),'invalid nested membership')
    require(p.testzip() is None,'nested CRC mismatch')
    manifest_bytes=p.read('manifest.json');manifest=json.loads(manifest_bytes)
    require(digest(manifest_bytes)==receipt['manifestSha256'],'manifest digest mismatch')
    require(manifest['source']==receipt['source'],'manifest/build source mismatch')
    require(manifest['source']['revision']==REV and manifest['source']['dirty'] is False and manifest['source']['changedPaths']==[],'source revision/dirty mismatch')
    wanted={'manifest.json',*[r['path'] for r in manifest['files']]};require(len(wanted)==len(manifest['files'])+1 and set(pn)==wanted,'manifest/nested membership mismatch')
    outer_names={n[len(prefix):] for n in names if n.startswith(prefix)};require(outer_names==wanted,'outer package membership mismatch')
    inventory=[]
    for name in sorted(pn):
     data=p.read(name);require(data==z.read(prefix+name),'outer/nested mismatch '+name)
     row={'path':name,**info(data)};inventory.append(row)
    require([r for r in inventory if r['path']!='manifest.json']==manifest['files'],'file size/hash mismatch')
    fs=json.loads(p.read('filesystem.json'));payloads={};recorded={r['path']:{'bytes':r['bytes'],'sha256':r['sha256']} for r in manifest['filesystemInventory']}
    for r in fs['files']:
     n=r['path'];require(n.startswith('/ack/') and safe(n[5:]) and n not in payloads,'invalid payload path')
     payloads[n]=info(base64.b64decode(r['data'],validate=True))
    require(payloads==recorded and len(payloads)==len(fs['files'])==len(manifest['filesystemInventory'])==manifest['filesystemFileCount'],'payload hash/inventory mismatch')
    details=manifest['capabilities']['targetDetails'];require(set(details)==set(manifest['capabilities']['targets']),'target detail mismatch')
    result={'archive':info(body),'manifestSha256':digest(manifest_bytes),'source':manifest['source'],'files':len(pn),'filesystemPayloads':len(payloads),'targets':len(details),'languageTargetPairs':sum(len(v['languages']) for v in details.values()),'packageInventorySha256':inv_hash(inventory),'native':manifest['native'],'status':'passed'}
    return result,manifest,inventory
  full,manifest,inventory=audit_package('wasm/package/','wasm/ack-wasm-cpm.zip','wasm/build-receipt.json')
  subset,subset_manifest,subset_inventory=audit_package('wasm-mips-only/.obj/wasm/package/','wasm-mips-only/.obj/wasm/ack-wasm.zip','wasm-mips-only/.obj/wasm/build-receipt.json')
  report['fullPackage']=full; report['mipsOnlyPackage']=subset
  report['sourceIdentity']=manifest['source']
  report['qualificationReceipts']=[];report['matrixArtifactAudit']=[];report['nativeInventoryChecks']=[];exhaustiveArtifacts=[]
  for name in [n for n in names if n.endswith('/qualification.json')]:
   d=json.loads(z.read(name)); row={'path':name,'sha256':digest(z.read(name)),'status':d.get('status')}
   require(d.get('status') in (None,'passed'),'non-passing qualification '+name)
   if 'passed' in d:require(d['passed'] is True,'false qualification result '+name);row['passed']=True
   if 'revision' in d:require(d['revision']==REV,'revision mismatch '+name);row['sourceVerified']=True
   for clean_field in ('sourceDirty','worktree_dirty'):
    if clean_field in d:require(d[clean_field] is False or d[clean_field]==[],'dirty receipt '+name)
   if 'results' in d and d.get('status') is None and 'passed' not in d:row['unaggregatedResultRows']=len(d['results'])
   current=subset if name.startswith('wasm-mips-only/') else full
   current_manifest=subset_manifest if name.startswith('wasm-mips-only/') else manifest
   current_inventory=subset_inventory if name.startswith('wasm-mips-only/') else inventory
   package=d.get('package')
   if isinstance(package,dict) and 'files' in package and 'sha256' in package:
    require(package['files']==current_inventory and package['sha256']==current['packageInventorySha256'],'receipt package mismatch '+name);row['packageBytesVerified']=True
   if 'buildManifest' in d:require(d['buildManifest']==current_manifest,'receipt manifest mismatch '+name);row['manifestVerified']=True
   source=d.get('compilerSource')
   if isinstance(source,dict):
    require(source['revision']==REV and source['dirty'] is False and source['changedPaths']==[],'receipt source mismatch '+name)
    require(source.get('sourceTreeSha256',source.get('sha256'))==current['source']['sourceTreeSha256'],'receipt source tree mismatch '+name);row['sourceVerified']=True
   if 'sourceRevision' in d:require(d['sourceRevision']==REV,'sourceRevision mismatch '+name);row['sourceVerified']=True
   if 'nativeToolchain' in d:
    nt=d['nativeToolchain'];require(nt['sha256']==inv_hash(nt['files'])==current_manifest['native']['toolchainSha256'],'native inventory fingerprint mismatch '+name)
    require(nt['fileCount']==len(nt['files'])==current_manifest['native']['toolchainFileCount'],'native file count mismatch')
    filemap={f['path']:f for f in nt['files']};require(len(filemap)==len(nt['files']),'duplicate staged path')
    require(filemap['bin/ack']['sha256']==current_manifest['native']['ackSha256'],'native driver mismatch')
    for f in current_manifest['filesystemInventory']:
     require(f['nativeSha256']==filemap[f['path'].removeprefix('/ack/')]['sha256'],'native payload digest mismatch '+f['path'])
    row['nativeStagingInventoryBound']=True
   if 'summary' in d:row['summary']=d['summary']
   if 'engine' in d:row['engine']=d['engine']
   if 'controls' in d:row['controls']=len(d['controls'])
   if 'downloads' in d:row['downloads']=len(d['downloads'])
   if 'executions' in d:row['executions']=len(d['executions'])
   report['qualificationReceipts'].append(row)
   if ('/targets/' in name or '/targets-node/' in name) and 'nativeCells' in d:
    root=name.removesuffix('qualification.json'); retained=[];native={}
    for cell in d['nativeCells']:
     key=tuple(cell[k] for k in ['target','language','profile','id','optimize']);require(key not in native,'duplicate native matrix cell');native[key]=cell
    allgroups={'native':d['nativeCells'],**{k:v['cells'] for k,v in d['engines'].items()}}
    group_results={}
    for group,cells in allgroups.items():
     require(len(cells)==d['expectedCells'],'matrix omitted cell');seen=set();passes=0;notrun=0
     for cell in cells:
      key=tuple(cell[k] for k in ['target','language','profile','id','optimize']);require(key not in seen and key in native,'wrong matrix cell');seen.add(key)
      a=cell['artifact'];actual=info(z.read(root+a['path']));require(actual=={k:a[k] for k in ['bytes','sha256']},'artifact mismatch '+root+a['path']);retained.append(a);exhaustiveArtifacts.append({'archivePath':root+a['path'],**a})
      if group!='native': require(z.read(root+a['path'])==z.read(root+native[key]['artifact']['path']),'hosted/native artifact bytes differ')
      e=cell['execution'];require(e['status'] in ['passed','not-run'],'bad execution status '+str(e['status']))
      if e['status']=='passed':
       runner=d['runners'][cell['target']]
       actual=e.get('guestStdout',e['stdout'])
       if runner.get('normalizeCRLF'): actual=actual.replace('\r\n','\n')
       if runner.get('normalizeLFCR'): actual=actual.replace('\n\r','\n')
       if runner.get('pc86BootLoop'):
        boot=e['bootObservation'];normal=boot['reachedBootTerminalLoop'] and boot['bodyHex'] is not None and boot['inputFlagsBefore']==boot['inputFlagsAfter']
        require(e['expectedExitCode'] is None and bytes.fromhex(boot['bodyHex']).decode('utf-8','replace')==e['guestStdout'],'PC boot evidence mismatch')
       else: normal=e['exitCode']==e['expectedExitCode']==0
       require(not e.get('timedOut',False) and normal and actual==e['normalizedOutput']==e['expectedOutput'] and e['stderr']=='','execution oracle mismatch '+name+' '+str(key))
       passes+=1
      else:notrun+=1
     group_results[group]={'cells':len(cells),'retainedArtifactHashesVerified':len(cells),'executionPassReceiptsVerified':passes,'explicitlyUnexecuted':notrun,'nativeByteComparisons':0 if group=='native' else len(cells)}
    require(d['retainedArtifacts']=={'fileCount':len(retained),'sha256':inv_hash(sorted(retained,key=lambda r:r['path']))},'retained artifact inventory mismatch')
    report['matrixArtifactAudit'].append({'path':name,'groups':group_results,'retainedInventoryVerified':True})
  audit_additional_retained_evidence(z,report,manifest)
  (OUT/'ack-wasm-140a162e.zip').write_bytes(z.read('wasm/ack-wasm-cpm.zip'))
  (OUT/'manifest.json').write_bytes(z.read('wasm/package/manifest.json'))
  (OUT/'build-receipt.json').write_bytes(z.read('wasm/build-receipt.json'))
  (OUT/'mips-manifest.json').write_bytes(z.read('wasm-mips-only/.obj/wasm/package/manifest.json'))
  (OUT/'mips-build-receipt.json').write_bytes(z.read('wasm-mips-only/.obj/wasm/build-receipt.json'))
 raw_inventory=json.dumps(sorted(exhaustiveArtifacts,key=lambda r:r['archivePath']),sort_keys=True,indent=2).encode()+b'\n'
 with gzip.GzipFile(filename=str(OUT/'retained-matrix-artifact-inventory.json.gz'),mode='wb',mtime=0) as f:f.write(raw_inventory)
 report['exhaustiveMatrixArtifacts']={'file':'retained-matrix-artifact-inventory.json.gz','entries':len(exhaustiveArtifacts),**info(raw_inventory)}
 report['checks'].append('All archive, manifest, payload, source, native-inventory and receipt-linkage checks passed.')
 sourcefiles=[]
 p=subprocess.Popen(['git','-C',REPO,'-c','tar.umask=0022','archive','--format=tar',REV],stdout=subprocess.PIPE)
 with tarfile.open(fileobj=p.stdout,mode='r|') as t:
  for member in t:
   if member.isdir():continue
   require(not any(member.name==x or member.name.startswith(x+'/') for x in manifest['sourceExcludedPaths']),'unexpected excluded tracked path')
   if member.issym():row={'path':member.name,'mode':0o777,'type':'symlink','target':member.linkname}
   elif member.isfile():row={'path':member.name,'mode':member.mode,'type':'file',**info(t.extractfile(member).read())}
   else:raise RuntimeError('unsupported source archive type')
   sourcefiles.append(row)
 require(p.wait()==0,'git archive failed')
 sourcefiles.sort(key=lambda r:r['path'])
 with gzip.GzipFile(filename=str(OUT/'source-inventory.json.gz'),mode='wb',mtime=0) as f:f.write(json.dumps(sourcefiles,sort_keys=True,indent=2).encode()+b'\n')
 sourcehash=inv_hash(sourcefiles)
 report['independentGitSourceInventory']={'revision':REV,'fileCount':len(sourcefiles),'sha256':sourcehash,'matches':sourcehash==manifest['source']['sourceTreeSha256'] and len(sourcefiles)==manifest['source']['sourceFileCount']}
 require(report['independentGitSourceInventory']['matches'],'independent git source inventory mismatch')
 report['status']='passed'
except Exception as error:
 report['status']='failed';report['error']=str(error)
finally:
 (OUT/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({'status':report['status'],'error':report.get('error'),'output':str(OUT/'audit.json'),'qualificationReceipts':len(report.get('qualificationReceipts',[]))},indent=2))
raise SystemExit(0 if report['status']=='passed' else 1)
