import base64,collections,hashlib,io,json,pathlib,subprocess,tarfile,zipfile,datetime,gzip,argparse,sys
parser=argparse.ArgumentParser(description='Independently audit the pinned integrated ACK Wasm CI artifact and source tree.')
parser.add_argument('--artifact',type=pathlib.Path,required=True)
parser.add_argument('--output',type=pathlib.Path,default=pathlib.Path(__file__).parent)
parser.add_argument('--repository',type=pathlib.Path,required=True,help='Any local ACK Git repository containing the pinned source commit')
parser.add_argument('--revision',required=True,help='Exact full Git revision built by the artifact')
parser.add_argument('--artifact-sha256',required=True,help='Expected GitHub artifact SHA-256, independently retrieved')
parser.add_argument('--artifact-bytes',required=True,type=int)
parser.add_argument('--run-id',required=True,type=int)
parser.add_argument('--artifact-id',required=True,type=int)
parser.add_argument('--job-id',type=int)
args=parser.parse_args()
if (len(args.revision)!=40 or any(c not in '0123456789abcdef' for c in args.revision)
    or len(args.artifact_sha256)!=64 or any(c not in '0123456789abcdef' for c in args.artifact_sha256)
    or args.artifact_bytes<=0 or args.run_id<=0 or args.artifact_id<=0):
 parser.error('expected full lowercase Git SHA, SHA-256 and positive artifact/run metadata')
OUT=args.output.resolve();OUT.mkdir(parents=True,exist_ok=True)
REPO=str(args.repository.resolve())
ARTIFACT=args.artifact.resolve()
REV=args.revision
REVIEWED_REVISION='c97d283d8df9c5500991f0750dde1b30de3207ed'
# Metadata arguments prevent accidentally reusing a predecessor artifact; they
# do not certify another implementation without reviewing these oracles.
if REV!=REVIEWED_REVISION: parser.error('this verifier is reviewed only for '+REVIEWED_REVISION)
def digest(data):return hashlib.sha256(data).hexdigest()
def inv_hash(rows):return digest(json.dumps(rows,sort_keys=True,separators=(',',':')).encode())
def info(data):return {'bytes':len(data),'sha256':digest(data)}
def require(ok,message):
 if not ok: raise RuntimeError(message)
def safe(name):
 p=pathlib.PurePosixPath(name)
 return bool(name) and not p.is_absolute() and '..' not in p.parts and '\\' not in name and str(p)==name.rstrip('/')

# Reviewed workflow/harness scope; expected rows are derived from the pinned
# capability catalog and independent fixture oracles below, not receipt totals.
MATRIX_REPORTS={
 'wasm/targets/chromium/qualification.json':{'node','chromium'},
 'wasm/targets/firefox/qualification.json':{'firefox'},
 'wasm/targets/webkit/qualification.json':{'webkit'},
 'wasm-mips-only/.obj/wasm/targets-node/qualification.json':{'node'},
}
AVAILABLE_TARGETS={'cpm','pc86','z80bench','linux386','linux68k','linuxmips','linuxppc',
 'em22','em24','em44','emvm','mcs51','stc12','stc15','stc15w','stc89'}
EDITOR_TARGETS=('cpm','em44','linux386','linuxppc','msdos86','rpi','stc89','stc15w')
RUNNER_KINDS={'cpm':'8080-cpm','pc86':'pc86-bios','z80bench':'8080-z80bench',
 'linux386':'qemu-i386','linux68k':'qemu-m68k','linuxmips':'qemu-mipsel','linuxppc':'qemu-ppc',
 'em22':'ack-em-interpreter','em24':'ack-em-interpreter','em44':'ack-em-interpreter','emvm':'ack-emvm-host',
 'mcs51':'emu8051-stc','stc12':'emu8051-stc','stc15':'emu8051-stc','stc15w':'emu8051-stc','stc89':'emu8051-stc'}

def verify_runners(runners,targets):
 require(set(runners)==set(targets),'matrix runner membership differs')
 for target,runner in runners.items():
  require(runner['status']==('available' if target in AVAILABLE_TARGETS else 'unavailable'),'matrix runner availability differs')
  if target not in AVAILABLE_TARGETS:continue
  require(runner['kind']==RUNNER_KINDS[target],'matrix CPU/interpreter kind differs')
  flags={'normalizeCRLF':target=='cpm','normalizeLFCR':target=='pc86','pc86BootLoop':target=='pc86',
         'guestExitStatusUnavailable':target in ('pc86','z80bench'),
         'exitStatusByte':target in ('mcs51','stc12','stc15','stc15w','stc89')}
  require(all(runner.get(key,False) is expected for key,expected in flags.items()),'matrix runner behavior flags differ')

def execution_expected(cell,oracles):
 if cell['target'] not in AVAILABLE_TARGETS:return False
 if (cell['target'] in ('pc86','z80bench') and oracles[cell['id']]['expectedOutput']==''
     and cell['id'] not in ('fortran-integer-core','fortran-integer-arrays')):return False
 return True

# These oracles are independent of the retained qualification JSON. Fixture
# text is recovered from the pinned Git object database, while output literals,
# selected cases and entrypoints are stated here explicitly after source review.
import functools
@functools.lru_cache(maxsize=None)
def git_source(name):
 require(safe(name),'unsafe source path')
 return subprocess.check_output(['git','-C',REPO,'show',REV+':'+name])

def fixture_oracles():
 public={}
 def add(ident,language,paths,entrypoints,output):
  public[ident]={'id':ident,'language':language,'files':{name:git_source(path).decode() for name,path in paths.items()},'entrypoints':entrypoints,'expectedOutput':output}
 add('hello','c',{'main.c':'tests/wasm/hello.c'},['main.c'],'ACK wasm C/CPM\n')
 add('integers','c',{'main.c':'tests/wasm/integers.c'},['main.c'],'CP/M sum=21 factorial=720 wrap=0\n')
 for ident,paths,entrypoints,output in (
  ('multiple',['include/value.h','lib/value.c','main.c'],['main.c','lib/value.c'],'multiple files: 22\n'),
  ('source-path',['nested/identity.h','nested/main.c'],['nested/main.c'],'source=nested/main.c\nheader=nested/identity.h\n')):
  add(ident,'c',{name:'tests/wasm/'+ident+'/'+name for name in paths},entrypoints,output)
 for language,basename,entrypoint,output in (
  ('pascal','hello.p','main.p','ACK wasm Pascal/CPM\n'),
  ('pascal','integers.p','main.p','Pascal sum=127 factorial=720\n'),
  ('pascal','sets.pas','main.pas','Pascal sets and .pas ok\n'),
  ('modula2','hello.mod','main.mod','ACK wasm Modula-2/CPM\n'),
  ('modula2','integers.mod','main.mod','Modula-2 sum=127 factorial=720\n'),
  ('basic','hello.bas','main.bas','ACK wasm BASIC/CPM\n'),
  ('basic','integers.bas','main.bas','BASIC sum= 91 factorial= 720 \n'),
  ('basic','strings.bas','main.bas','ACK wasm BASIC strings ok\n'),
  ('basic','syntax.bas','main.bas','ACK BASIC syntax and EOF ok\n')):
  add(language+'-'+pathlib.Path(basename).stem,language,{entrypoint:'tests/wasm/'+language+'/'+basename},[entrypoint],output)
 add('modula2-multiple','modula2',{n:'tests/wasm/modula2/multiple/'+n for n in ('Values.def','Values.mod','main.mod')},['Values.mod','main.mod'],'Modula-2 modules=23\n')
 add('fortran-hello','fortran',{'main.f':'tests/wasm/fortran/hello.f'},['main.f'],'ACK wasm Fortran\n')
 add('fortran-integers','fortran',{'main.f':'tests/wasm/fortran/integers.f','square.f':'tests/wasm/fortran/square.f','values.inc':'tests/wasm/fortran/values.inc'},['main.f','square.f'],'Fortran sum=  91 product= 720\n')
 add('occam-hello','occam',{'main.ocm':'tests/occam/hello.ocm'},['main.ocm'],'ACK\n')
 add('occam-channels','occam',{'main.ocm':'tests/occam/channels.ocm'},['main.ocm'],'100000\nABCD\n')
 public['changed-source']={'id':'changed-source','language':'c','files':{'main.c':'#include <stdio.h>\nint main(void) { puts("ACK fresh instance"); return 0; }\n'},'entrypoints':['main.c'],'expectedOutput':'ACK fresh instance\n'}
 selected=('hello','integers','pascal-hello','pascal-integers','modula2-hello','modula2-integers','basic-hello','basic-integers','fortran-hello','fortran-integers','occam-hello','occam-channels')
 matrix={name:{**public[name],'files':dict(public[name]['files']),'profile':'console'} for name in selected}
 before='name, sum, product, wrap + 1U);'
 after='name, sum, product, (unsigned int)(unsigned short)(wrap + 1U));'
 require(matrix['integers']['files']['main.c'].count(before)==1,'portable fixture source changed')
 matrix['integers']['files']['main.c']=matrix['integers']['files']['main.c'].replace(before,after)
 for language,extension,names in (
  ('c','c',('arithmetic','arrays')),('pascal','p',('arithmetic','arrays')),
  ('modula2','mod',('arithmetic','arrays')),('basic','bas',('arithmetic','branches')),
  ('fortran','f',('core','arrays')),('occam','ocm',('arithmetic','arrays'))):
  for name in names:
   path=('tests/fortran/integer-'+name+'.f' if language=='fortran' else
         'tests/occam-i51/'+('integers' if name=='arithmetic' else name)+'.ocm' if language=='occam' else
         'tests/smallboard-runtime/'+language+'-'+name+'.'+extension)
   ident=language+'-integer-'+name;entrypoint='main.'+extension
   matrix[ident]={'id':ident,'language':language,'profile':'integer','files':{entrypoint:git_source(path).decode()},'entrypoints':[entrypoint],'expectedOutput':''}
 for name,entrypoint,output in (
  ('hello','main.8','ACK Algol 68\n'),('runtime','main.a68','Algol 68 runtime: 18 checks, 0 failures\n')):
  ident='algol68-'+name
  matrix[ident]={'id':ident,'language':'algol68','profile':'console','files':{entrypoint:git_source('tests/a68-bootstrap/'+name+'.8').decode()},'entrypoints':[entrypoint],'expectedOutput':'STARTING ...\n'+output+'\n ... AND YET ANOTHER ALGOL68 PROGRAM RUNS TO COMPLETION\n'}
 require(len(public)==19 and len(matrix)==26,'oracle fixture count changed')
 return public,matrix

def verify_fixture_records(records,expected,raw=False):
 require(len(records)==len(expected) and {r['id'] for r in records}==set(expected),'fixture record membership differs from pinned source oracle')
 for record in records:
  oracle=expected[record['id']]
  for key in ('language','entrypoints','expectedOutput'):
   require(record[key]==oracle[key],'fixture '+key+' differs from independent oracle: '+record['id'])
  if 'profile' in oracle:require(record['profile']==oracle['profile'],'fixture profile differs from independent oracle')
  files=oracle['files'] if raw else {name:digest(data.encode()) for name,data in oracle['files'].items()}
  require(record['files']==files,'fixture source bytes differ from pinned Git: '+record['id'])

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
 verify_fixture_records(primary['fixtures'],public_oracles)
 require(set(primary['engines'])=={'node','chromium'},'public compiler host membership differs')
 public_expected_keys={(name,opt) for name in public_oracles for opt in ((0,) if name=='changed-source' else (0,1))}
 require(len(primary['nativeCells'])==37 and {(r['id'],r['optimize']) for r in primary['nativeCells']}==public_expected_keys,'public matrix membership differs from independent source oracle')
 stages={r['path']:r for r in primary['nativeToolchain']['files']}
 occam=[]
 for target in ('em22','em24','em44','emvm','linux386','linux68k','linuxmips','linuxppc'):
  root='wasm/occam-runtime/'+target+'/'
  d=json.loads(z.read(root+'qualification.json'))
  require(d['revision']==REV and d['worktree_dirty'] is False and d['retained_evidence_version']==1,'Occam source identity/schema mismatch')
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
   source_file=row['source_file'];require(safe(source_file),'unsafe retained Occam source')
   source_data=z.read(root+source_file)
   require(digest(source_data)==row['source_sha256'],'retained Occam source hash mismatch')
   retained.append({'archivePath':root+source_file,**info(source_data),'scope':'occam-retained-source'})
   compile_stderr=bytes.fromhex(row['compile']['stderr_hex'])
   if kind=='compile-rejection':
    text,diagnostic=negative[name];data=z.read(root+'reject-'+name+'.ocm')
    require(data==source_data==text.encode() and row['source_sha256']==digest(data),'Occam negative source mismatch')
    require(0<row['returncode']<128 and row['diagnostic']==diagnostic.decode(),'Occam rejection exit/label mismatch')
    require(row['compile']['returncode']==row['returncode'] and diagnostic in compile_stderr,'actual Occam compiler diagnostic/exit mismatch')
    entry.update(returncode=row['returncode'],diagnosticLabel=row['diagnostic'],actualStderrRetained=True,actualStderrSha256=digest(compile_stderr))
   else:
    source=row['source'];require(source_data==git_bytes(source) and digest(source_data)==row['source_sha256'],'Occam fixture source mismatch')
    require(row['compile']['returncode']==0,'Occam compilation did not succeed')
    actual_stderr=bytes.fromhex(row['stderr_hex'])
    binary_name='alt-input' if name.startswith('alt-input-nonblock-') else name
    binary_path=root+binary_name+'-O'+str(opt)+'.exe'
    data=z.read(binary_path);require(info(data)=={'bytes':row['binary_bytes'],'sha256':row['binary_sha256']},'Occam program hash mismatch')
    retained.append({'archivePath':binary_path,**info(data),'scope':'occam-row','case':name,'optimization':opt})
    output=bytes.fromhex(row['stdout_hex'])
    if kind=='execution':
     require(row['returncode']==0 and actual_stderr==b'','Occam successful fixture exit/stderr mismatch')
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
     if name=='files':
      file=row['file_output'];require(file['path']=='files-O'+str(opt)+'.roundtrip.bin','Occam file output path differs')
      data=z.read(root+file['path'])
      require(data==b'\x00\xffA\n' and info(data)=={k:file[k] for k in ('bytes','sha256')},'Occam file roundtrip bytes differ')
      retained.append({'archivePath':root+file['path'],**info(data),'scope':'occam-file-output'})
      entry['actualFileOutputVerified']=True
    elif kind=='runtime-rejection':
     diagnostic={'bounds':'array bound error','deadlock':'DEADLOCK'}[name]
     require(source=='tests/occam/'+name+'.ocm' and row['returncode'] in (-6,134) and row['diagnostic']==diagnostic and output==b'','Occam runtime rejection mismatch')
     require(diagnostic.encode() in actual_stderr,'actual Occam runtime diagnostic missing')
     entry.update(returncode=row['returncode'],diagnosticLabel=row['diagnostic'],actualStderrRetained=True,actualStderrSha256=digest(actual_stderr))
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
 report['occamRowAudit']={'status':'passed-retained-fields','harnessSha256':digest(harness),'rows':sum(r['rows'] for r in occam),'targets':occam,'limits':['Full original compiler/runtime command-path bindings and corruption replay are checked by the separate Occam retained-evidence audit.','Terminal modes and descriptor preservation remain checked boolean observations, not underlying termios/descriptor snapshots.']}
 # The public CP/M compiler contract retains native plus Node/Chromium programs.
 public_root='wasm/check/';native={(r['id'],r['optimize']):r for r in primary['nativeCells']};public_records=[];groups={}
 fixture_map=public_oracles
 for group,cells in {'native':primary['nativeCells'],**{k:v['cells'] for k,v in primary['engines'].items()}}.items():
  keys=[(r['id'],r['optimize']) for r in cells];require(len(keys)==len(set(keys)) and set(keys)==set(native),'public compiler cells differ')
  for cell in cells:
   a=cell['artifact'];data=z.read(public_root+a['path']);require(info(data)=={k:a[k] for k in ('bytes','sha256')},'public compiler artifact mismatch')
   if group=='native':
    parent=public_root+a['path'].rsplit('/',1)[0]+'/'
    for source_name,source_text in public_oracles[cell['id']]['files'].items():require(z.read(parent+source_name)==source_text.encode(),'retained public native input differs from pinned source fixture')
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
  require(d['selectedTargets']==list(EDITOR_TARGETS),'editor target membership differs from reviewed workflow')
  for path,value in d['harness'].items():require(digest(git_bytes(path))==value,'editor harness hash differs')
  expected_downloads={}
  starters={'c':'hello','pascal':'pascal-hello','modula2':'modula2-hello','basic':'basic-hello',
            'fortran':'fortran-hello','occam':'occam-hello','algol68':'algol68-hello'}
  for target in EDITOR_TARGETS:
   for language in catalog[target]['languages']:
    profile=catalog[target].get('languageProfiles',{}).get(language,'console')
    fixture=language+'-integer-'+('core' if language=='fortran' else 'arithmetic') if profile=='integer' else starters[language]
    expected_downloads[target+'-'+language]=(target,language,fixture,0)
    if profile=='integer':expected_downloads[target+'-'+language+'-integer-starter']=(target,language,fixture,0)
  require(len(d['downloads'])==len(expected_downloads) and {r['name'] for r in d['downloads']}==set(expected_downloads),'editor download membership differs')
  names=[]
  for download in d['downloads']:
   require(tuple(download[k] for k in ('target','language','fixture','optimize'))==expected_downloads[download['name']],'editor source/target selection differs')
   a=download['artifact'];names.append(a['path']);data=z.read(root+a['path']);require(info(data)=={k:a[k] for k in ('bytes','sha256')},'editor download hash mismatch')
   reference=[r for r in oracle['nativeCells'] if (r['target'],r['language'],r['id'],r['optimize'])==(download['target'],download['language'],download['fixture'],download['optimize'])]
   require(len(reference)==1 and reference[0]['artifact']==download['nativeArtifact'],'editor selected wrong native oracle')
   require(download['nativeByteIdentity'] is True and data==z.read(oracle_root+download['nativeArtifact']['path']),'editor download/native bytes differ')
   retained.append({'archivePath':root+a['path'],**a,'scope':'target-editor'})
  require(len(names)==len(set(names))==len(expected_downloads),'editor download membership mismatch')
  editors.append({'engine':engine,'status':'passed','downloadedArtifacts':len(names),'nativeByteComparisons':len(names),'nativeQualificationSha256':digest(oracle_bytes)})
 report['targetEditorArtifactAudit']={'status':'passed','downloadedArtifacts':sum(r['downloadedArtifacts'] for r in editors),'engines':editors}
 raw=json.dumps(sorted(retained,key=lambda r:(r['archivePath'],r.get('case',''))),sort_keys=True,indent=2).encode()+b'\n'
 with gzip.GzipFile(filename=str(OUT/'additional-artifact-inventory.json.gz'),mode='wb',mtime=0) as f:f.write(raw)
 report['additionalArtifactInventory']={'path':'additional-artifact-inventory.json.gz','records':len(retained),**info(raw)}

report={'schemaVersion':2,'status':'running','auditedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'runId':args.run_id,'jobId':args.job_id,'artifactId':args.artifact_id,'expectedRevision':REV,'expectedArtifact':{'bytes':args.artifact_bytes,'sha256':args.artifact_sha256},'checks':[],'limitations':['Verifies downloaded bytes and retained CI evidence; does not rerun compiler or browser execution.','This qualification is specific to the stated integrated source; later sources need their own qualification.','macOS/native and final integration gate status are tracked separately.']}
report['verificationProgram']={'path':'audit.py','sha256':digest(pathlib.Path(__file__).read_bytes())}
report['limitations'].extend([
 'All retained qualification JSON reports receive top-level/source/package linkage checks; matrix, public compiler, editor downloads and Occam rows receive the deeper audits described below. Other runtime/helper rows are not exhaustively replayed.',
 'Native toolchain inventories are internally verified and source/package-bound, but absent native executable bytes are not independently rehashed or rebuilt.',
 'Actual EM library regeneration is audited separately; this verifier does not re-audit its complete member/archive recipe evidence.',
 'Unexecuted full-matrix cells remain explicit. No physical hardware, mobile/webview, fresh bootstrap, whole-distribution or cross-host reproducibility claim.',
 'The compact raw-receipt bundle preserves reports, fixture input cases, package identities and Occam interpreter logs. The separate retained-binaries bundle preserves checked program/source/file bytes; native compiler executables are absent.'
])
try:
 public_oracles,matrix_oracles=fixture_oracles()
 catalog=json.loads(git_source('wasm/targets.json'))['targets']
 maintained_paths=subprocess.check_output(['git','-C',REPO,'ls-tree','-r','--name-only',REV,'plat'],text=True).splitlines()
 maintained={p.split('/')[1] for p in maintained_paths if p.startswith('plat/') and p.count('/')==2 and p.endswith('/build.py')}
 require(set(catalog)==maintained and len(catalog)==23 and sum(len(v['languages']) for v in catalog.values())==148,'source catalog omitted maintained platform or changed its qualification scope')
 artifact=ARTIFACT.read_bytes()
 report['artifact']=info(artifact)
 require(report['artifact']==report['expectedArtifact'],'download differs from independently supplied GitHub artifact metadata')
 del artifact
 with zipfile.ZipFile(ARTIFACT) as z:
  names=z.namelist(); require(len(names)==len(set(names)),'outer duplicate names'); require(all(safe(n) for n in names),'unsafe outer path'); require(z.testzip() is None,'outer CRC error')
  matrix_paths={n for n in names if n.endswith('/qualification.json') and ('/targets/' in n or '/targets-node/' in n)}
  require(matrix_paths==set(MATRIX_REPORTS),'matrix receipt/host membership differs from reviewed workflow')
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
    for target,detail in details.items():
     require(target in catalog and {k:v for k,v in detail.items() if k!='stages'}==catalog[target],'packaged target contract differs from pinned source catalog: '+target)
    result={'archive':info(body),'manifestSha256':digest(manifest_bytes),'source':manifest['source'],'files':len(pn),'filesystemPayloads':len(payloads),'targets':len(details),'languageTargetPairs':sum(len(v['languages']) for v in details.values()),'packageInventorySha256':inv_hash(inventory),'native':manifest['native'],'status':'passed'}
    return result,manifest,inventory
  full,manifest,inventory=audit_package('wasm/package/','wasm/ack-wasm-cpm.zip','wasm/build-receipt.json')
  subset,subset_manifest,subset_inventory=audit_package('wasm-mips-only/.obj/wasm/package/','wasm-mips-only/.obj/wasm/ack-wasm.zip','wasm-mips-only/.obj/wasm/build-receipt.json')
  report['fullPackage']=full; report['mipsOnlyPackage']=subset
  require(set(manifest['capabilities']['targetDetails'])==set(catalog),'full package omits source catalog targets')
  require(set(subset_manifest['capabilities']['targetDetails'])=={'linuxmips'},'isolated MIPS package target set differs')
  report['independentFixtureOracles']={'sourceCatalogTargets':len(catalog),'sourceCatalogLanguageTargetPairs':sum(len(v['languages']) for v in catalog.values()),'matrixFixtures':len(matrix_oracles),'publicFixtures':len(public_oracles),'method':'Reviewed explicit output literals and entrypoint selections, paired with exact pinned Git fixture bytes; packaged target contracts also compared to pinned source catalog and maintained plat/*/build.py membership.'}
  report['sourceIdentity']=manifest['source']
  report['qualificationReceipts']=[];report['matrixArtifactAudit']=[];report['nativeInventoryChecks']=[];exhaustiveArtifacts=[]
  for name in [n for n in names if n.endswith('/qualification.json')]:
   d=json.loads(z.read(name)); row={'path':name,'sha256':digest(z.read(name)),'status':d.get('status')}
   if name in MATRIX_REPORTS:
    required={'status','nativeCells','engines','requestedHosts','compilerSource','package','buildManifest',
              'nativeToolchain','nativeIdentity','runners','requestedTargets','allAdvertisedTargets','expectedCells',
              'fixtures','hostedCaseInput','harness','retainedArtifacts'}
    require(required<=set(d) and d['status']=='passed','required matrix fields/status missing')
    require(all(isinstance(d[key],dict) for key in ('compilerSource','package','buildManifest','nativeToolchain','nativeIdentity')),'required matrix provenance malformed')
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
   if name in MATRIX_REPORTS:
    root=name.removesuffix('qualification.json'); retained=[];native={}
    require(d['package']=={'files':current_inventory,'sha256':current['packageInventorySha256']},'required matrix package inventory differs')
    require(d['nativeIdentity']==current_manifest['native'],'required matrix native identity differs')
    require(set(d['harness'])=={'scripts/test-wasm-targets.py','tests/wasm/target-contract.mjs','tests/wasm/target-node.mjs'},'matrix harness membership differs')
    require(set(d['engines'])==MATRIX_REPORTS[name] and set(d['requestedHosts'])==MATRIX_REPORTS[name],'matrix host membership differs')
    verify_fixture_records(d['fixtures'],matrix_oracles)
    expected_keys=set()
    require(d['requestedTargets']==current_manifest['capabilities']['targets'] and d['allAdvertisedTargets'] is True,'matrix does not cover its complete advertised package')
    verify_runners(d['runners'],d['requestedTargets'])
    for target in d['requestedTargets']:
     detail=catalog[target]
     for language in detail['languages']:
      profile=detail.get('languageProfiles',{}).get(language,'console')
      chosen=[f for f in matrix_oracles.values() if f['language']==language and f['profile']==profile]
      require(len(chosen)==2,'independent matrix fixture selection is incomplete')
      expected_keys.update((target,language,profile,f['id'],opt) for f in chosen for opt in (0,1))
    require(d['expectedCells']==len(expected_keys),'matrix expected count differs from independent catalog')
    case_record=d['hostedCaseInput'];case_bytes=z.read(root+case_record['path'])
    require(info(case_bytes)=={k:case_record[k] for k in ('bytes','sha256')},'matrix hosted-case input bytes differ')
    case_input=json.loads(case_bytes)
    verify_fixture_records(case_input['fixtures'],matrix_oracles,raw=True)
    require(case_input['capabilities']==current_manifest['capabilities'] and case_input['targets']==d['requestedTargets'],'matrix hosted input has a different capability catalog')
    require(len(case_input['cells'])==len(expected_keys) and {tuple(c[k] for k in ('target','language','profile','id','optimize')) for c in case_input['cells']}==expected_keys,'hosted input cells differ from independent expected set')
    for harness_path,harness_sha in d['harness'].items():require(digest(git_source(harness_path))==harness_sha,'matrix harness source hash differs')
    for cell in d['nativeCells']:
     key=tuple(cell[k] for k in ['target','language','profile','id','optimize']);require(key not in native,'duplicate native matrix cell');native[key]=cell
    require(set(native)==expected_keys,'native matrix omitted or substituted independently expected cell')
    expected_execution_count=sum(execution_expected(cell,matrix_oracles) for cell in native.values())
    allgroups={'native':d['nativeCells'],**{k:v['cells'] for k,v in d['engines'].items()}}
    group_results={}
    for group,cells in allgroups.items():
     require(len(cells)==d['expectedCells'],'matrix omitted cell');seen=set();passes=0;notrun=0
     for cell in cells:
      key=tuple(cell[k] for k in ['target','language','profile','id','optimize']);require(key not in seen and key in native,'wrong matrix cell');seen.add(key)
      detail=catalog[cell['target']]
      require(cell['filename']=='program'+detail['extension'] and cell['maxArtifactBytes']==detail['maxArtifactBytes'],'matrix artifact contract differs')
      if group=='native':
       comp=cell['compile'];require(comp['status']=='passed' and comp['exitCode']==0 and comp['timedOut'] is False,'native compilation did not pass')
       parent=root+cell['artifact']['path'].rsplit('/',1)[0]+'/'
       for source_name,source_text in matrix_oracles[cell['id']]['files'].items():require(z.read(parent+source_name)==source_text.encode(),'retained matrix native input differs from pinned source fixture')
      else:
       require(cell['status']=='passed' and cell['stages'] and all(s['exitCode']==0 for s in cell['stages']),'hosted compiler stage did not pass')
      a=cell['artifact'];actual=info(z.read(root+a['path']));require(actual=={k:a[k] for k in ['bytes','sha256']},'artifact mismatch '+root+a['path']);retained.append(a);exhaustiveArtifacts.append({'archivePath':root+a['path'],**a})
      if group!='native': require(z.read(root+a['path'])==z.read(root+native[key]['artifact']['path']),'hosted/native artifact bytes differ')
      e=cell['execution'];require(e['status'] in ['passed','not-run'],'bad execution status '+str(e['status']))
      require((e['status']=='passed')==execution_expected(cell,matrix_oracles),'matrix execution membership differs from reviewed runners and fixture contracts')
      if e['status']=='passed':
       runner=d['runners'][cell['target']]
       require(('guestStdout' in e)==(cell['target']=='pc86'),'unexpected guest stdout override')
       actual=e['guestStdout'] if cell['target']=='pc86' else e['stdout']
       if cell['target']=='cpm': actual=actual.replace('\r\n','\n')
       if cell['target']=='pc86': actual=actual.replace('\n\r','\n')
       if cell['target']=='pc86':
        boot=e['bootObservation'];normal=boot['reachedBootTerminalLoop'] and boot['bodyHex'] is not None and boot['inputFlagsBefore']==boot['inputFlagsAfter']
        require(e['expectedExitCode'] is None and bytes.fromhex(boot['bodyHex']).decode('utf-8','replace')==e['guestStdout'],'PC boot evidence mismatch')
       else: normal=e['exitCode']==e['expectedExitCode']==0
       require(not e.get('timedOut',False) and normal and actual==e['normalizedOutput']==e['expectedOutput'] and e['stderr']=='','execution oracle mismatch '+name+' '+str(key))
       status_byte=cell['target'] in ('mcs51','stc12','stc15','stc15w','stc89')
       require(bool(runner.get('exitStatusByte'))==status_byte,'runner exit-byte contract differs from qualified target')
       require(e['expectedOutput']==matrix_oracles[cell['id']]['expectedOutput']+('\0' if status_byte else ''),'matrix expected output differs from independent fixture oracle')
       passes+=1
      else:
       require(isinstance(e.get('reason'),str) and bool(e['reason']),'unexecuted matrix cell lacks a reason')
       notrun+=1
     group_results[group]={'cells':len(cells),'retainedArtifactHashesVerified':len(cells),'executionPassReceiptsVerified':passes,'explicitlyUnexecuted':notrun,'nativeByteComparisons':0 if group=='native' else len(cells)}
     require((passes,notrun)==(expected_execution_count,len(expected_keys)-expected_execution_count),'execution coverage differs from pinned expected boundary')
    require(d['retainedArtifacts']=={'fileCount':len(retained),'sha256':inv_hash(sorted(retained,key=lambda r:r['path']))},'retained artifact inventory mismatch')
    report['matrixArtifactAudit'].append({'path':name,'groups':group_results,'retainedInventoryVerified':True})
  require({r['path'] for r in report['matrixArtifactAudit']}==set(MATRIX_REPORTS) and len(report['matrixArtifactAudit'])==len(MATRIX_REPORTS),'required matrix receipt was not deeply audited')
  audit_additional_retained_evidence(z,report,manifest)
  (OUT/('ack-wasm-'+REV[:8]+'.zip')).write_bytes(z.read('wasm/ack-wasm-cpm.zip'))
  (OUT/('ack-wasm-mips-'+REV[:8]+'.zip')).write_bytes(z.read('wasm-mips-only/.obj/wasm/ack-wasm.zip'))
  (OUT/'manifest.json').write_bytes(z.read('wasm/package/manifest.json'))
  (OUT/'build-receipt.json').write_bytes(z.read('wasm/build-receipt.json'))
  (OUT/'mips-manifest.json').write_bytes(z.read('wasm-mips-only/.obj/wasm/package/manifest.json'))
  (OUT/'mips-build-receipt.json').write_bytes(z.read('wasm-mips-only/.obj/wasm/build-receipt.json'))
  receipt_paths={n for n in names if n.endswith('/qualification.json')}
  receipt_paths.update(('wasm/build-receipt.json','wasm/package/manifest.json',
   'wasm-mips-only/.obj/wasm/build-receipt.json','wasm-mips-only/.obj/wasm/package/manifest.json'))
  for matrix_report in report['matrixArtifactAudit']:
   path=matrix_report['path'];d=json.loads(z.read(path));receipt_paths.add(path.removesuffix('qualification.json')+d['hostedCaseInput']['path'])
  receipt_paths.add('wasm/check/cases.json')
  for target in report['occamRowAudit']['targets']:
   root='wasm/occam-runtime/'+target['target']+'/'
   d=json.loads(z.read(root+'qualification.json'))
   receipt_paths.update(root+r['interpreter_log'] for r in d['results'] if 'interpreter_log' in r)
  raw_rows=[{'path':name,**info(z.read(name))} for name in sorted(receipt_paths)]
  raw_manifest={'schemaVersion':1,'source':REV,'artifactId':args.artifact_id,'artifactSha256':report['artifact']['sha256'],'files':raw_rows,'inventorySha256':inv_hash(raw_rows)}
  bundle=OUT/'raw-receipts.tar.xz'
  with tarfile.open(bundle,'w:xz') as t:
   for name in sorted(receipt_paths):
    data=z.read(name);entry=tarfile.TarInfo(name);entry.size=len(data);entry.mode=0o644;entry.mtime=0;t.addfile(entry,io.BytesIO(data))
   data=json.dumps(raw_manifest,sort_keys=True,indent=2).encode()+b'\n';entry=tarfile.TarInfo('inventory.json');entry.size=len(data);entry.mode=0o644;entry.mtime=0;t.addfile(entry,io.BytesIO(data))
  report['rawReceipts']={'path':bundle.name,**info(bundle.read_bytes()),'regularFiles':len(raw_rows),'inventorySha256':inv_hash(raw_rows),'expandedPayloadBytes':sum(r['bytes'] for r in raw_rows)}
  (OUT/'raw-receipts-inventory.json').write_text(json.dumps(raw_manifest,sort_keys=True,indent=2)+'\n')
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
 report['independentGitSourceInventory']={'revision':REV,'gitTree':subprocess.check_output(['git','-C',REPO,'rev-parse',REV+'^{tree}'],text=True).strip(),'fileCount':len(sourcefiles),'sha256':sourcehash,'matches':sourcehash==manifest['source']['sourceTreeSha256'] and len(sourcefiles)==manifest['source']['sourceFileCount']}
 require(report['independentGitSourceInventory']['matches'],'independent git source inventory mismatch')
 report['status']='passed'
except Exception as error:
 report['status']='failed';report['error']=str(error)
finally:
 (OUT/'report.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({'status':report['status'],'error':report.get('error'),'output':str(OUT/'report.json'),'qualificationReceipts':len(report.get('qualificationReceipts',[]))},indent=2))
raise SystemExit(0 if report['status']=='passed' else 1)
