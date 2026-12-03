#!/usr/bin/env python3
"""Independent read-only review of ACK target-matrix evidence, without harness imports or execution."""
import argparse, base64, collections, datetime, hashlib, json, pathlib, re, subprocess, zipfile
from urllib.parse import urlparse
def exact_hex(length):
 def parse(value):
  if re.fullmatch('[0-9a-f]{'+str(length)+'}',value) is None:
   raise argparse.ArgumentTypeError('must be '+str(length)+' lowercase hexadecimal characters')
  return value
 return parse
def positive_id(value):
 try:number=int(value)
 except ValueError:raise argparse.ArgumentTypeError('must be a positive integer')
 if number<=0:raise argparse.ArgumentTypeError('must be a positive integer')
 return number
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--zip',required=True,help='Existing downloaded artifact ZIP; no download or extraction is performed')
p.add_argument('--repo',default='/tmp/ack-963865bfbe75',help='Git repository containing the exact tested source objects')
p.add_argument('--output',default='/tmp/ack-w64-final-963865bfbe75/target-matrix-review.json')
p.add_argument('--revision',required=True,type=exact_hex(40),help='Exact tested Git commit, not a branch or abbreviated hash')
p.add_argument('--artifact-sha256',required=True,type=exact_hex(64),help='Expected SHA-256 from independently retrieved artifact metadata')
p.add_argument('--artifact-id',required=True,type=positive_id)
p.add_argument('--run-id',required=True,type=positive_id)
p.add_argument('--job-id',required=True,type=positive_id)
a=p.parse_args()
REV=a.revision
ZIP_SHA=a.artifact_sha256
checks=collections.Counter(); context='initialization'
result={'schemaVersion':1,'review':'independent retained target-matrix audit','testedRevision':REV,
 'observedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'scope':'Read-only ZIP and git object inspection; no harness imports, compiler reruns, or extraction.',
 'artifact':{'id':a.artifact_id,'runId':a.run_id,'jobId':a.job_id,'expectedSha256':ZIP_SHA},'reports':{}}
def require(value,message):
 if not value: raise AssertionError(context+': '+message)
 checks['assertions']+=1
def digest(b):return hashlib.sha256(b).hexdigest()
def inventory(items):return digest(json.dumps(items,sort_keys=True,separators=(',',':')).encode())
def source(path):return subprocess.check_output(['git','-C',a.repo,'show',REV+':'+path])
def key(c):return tuple(c[k] for k in ('target','language','id','optimize'))
def records(cells):
 r={key(c):c for c in cells};require(len(r)==len(cells),'duplicate matrix cells');return r

def main():
 global context
 with open(a.zip,'rb') as f:actual_zip=hashlib.file_digest(f,'sha256').hexdigest()
 require(actual_zip==ZIP_SHA,'downloaded ZIP hash differs from published artifact')
 result['artifact'].update(bytes=pathlib.Path(a.zip).stat().st_size,sha256=actual_zip)
 with zipfile.ZipFile(a.zip) as z:
  names=[i.filename for i in z.infolist() if not i.is_dir()]
  require(len(names)==len(set(names)),'duplicate ZIP file names');names=set(names)
  def read(n):return z.read(n)
  def js(n):return json.loads(read(n))
  def file_identity(n,rec):
   data=read(n); require(len(data)==rec['bytes'] and digest(data)==rec['sha256'],'retained file size/hash mismatch: '+n)
   checks['hashedRetainedFiles']+=1;return data
  manifest=js('wasm/package/manifest.json'); caps=manifest['capabilities']; catalog=json.loads(source('wasm/targets.json'))
  require(manifest['source']['revision']==REV and manifest['source']['dirty'] is False and manifest['source']['changedPaths']==[],'manifest does not claim exact clean source')
  require(js('wasm/build-receipt.json')['source']==manifest['source'],'build receipt source differs')
  require(set(caps['targets'])==set(catalog['targets']) and len(caps['targets'])==23,'target set differs from tested source catalog')
  for target,detail in catalog['targets'].items():require(all(caps['targetDetails'][target].get(k)==v for k,v in detail.items()),'source catalog field mismatch: '+target)
  package=[]
  for n in sorted(n for n in names if n.startswith('wasm/package/')):
   data=read(n);package.append({'path':n[len('wasm/package/'):],'bytes':len(data),'sha256':digest(data)})
  package_identity={'sha256':inventory(package),'files':package}
  require(len(package)==151 and manifest['files']==[i for i in package if i['path']!='manifest.json'],'actual package inventory differs from manifest')
  result['source']=manifest['source'];result['package']={'files':len(package),'sha256':package_identity['sha256']}
  known_expected={'hello':'ACK wasm C/CPM\n','integers':'CP/M sum=21 factorial=720 wrap=0\n',
   'pascal-hello':'ACK wasm Pascal/CPM\n','pascal-integers':'Pascal sum=127 factorial=720\n',
   'modula2-hello':'ACK wasm Modula-2/CPM\n','modula2-integers':'Modula-2 sum=127 factorial=720\n',
   'basic-hello':'ACK wasm BASIC/CPM\n','basic-integers':'BASIC sum= 91 factorial= 720 \n',
   'fortran-hello':'ACK wasm Fortran\n','fortran-integers':'Fortran sum=  91 product= 720\n',
   'occam-hello':'ACK\n','occam-channels':'100000\nABCD\n',
   'algol68-hello':'STARTING ...\nACK Algol 68\n\n ... AND YET ANOTHER ALGOL68 PROGRAM RUNS TO COMPLETION\n',
   'algol68-runtime':'STARTING ...\nAlgol 68 runtime: 18 checks, 0 failures\n\n ... AND YET ANOTHER ALGOL68 PROGRAM RUNS TO COMPLETION\n'}
  baseline_native=None;baseline_cases=None;baseline_toolchain=None
  for browser,expected_hosts in [('chromium',['node','chromium']),('firefox',['firefox']),('webkit',['webkit'])]:
   prefix='wasm/targets/'+browser+'/';context=browser
   report_data=read(prefix+'qualification.json');r=json.loads(report_data);case_data=read(prefix+'cases.json');cases=json.loads(case_data)
   require(r['schemaVersion']==1 and r['status']=='passed','incomplete qualification report')
   require(r['requestedHosts']==expected_hosts and set(r['engines'])==set(expected_hosts),'host membership differs')
   require(r['requestedTargets']==caps['targets'] and r['allAdvertisedTargets'] is True,'target membership differs')
   require(r['buildManifest']==manifest and r['package']==package_identity,'matrix package does not match retained package bytes')
   s=r['compilerSource'];require(s['revision']==REV and s['dirty'] is False and s['changedPaths']==[],'matrix source is not exact clean source')
   require(s['repository']==manifest['source']['repository'] and s['sha256']==manifest['source']['sourceTreeSha256'] and s['excludedPaths']==manifest['sourceExcludedPaths'],'source provenance fields differ')
   require(r['nativeIdentity']==manifest['native'],'native identity differs from package build')
   nt=r['nativeToolchain'];require(nt['fileCount']==len(nt['files'])==647 and nt['sha256']==inventory(nt['files'])==r['nativeIdentity']['toolchainSha256'],'native inventory hash/count differs')
   require(next(i['sha256'] for i in nt['files'] if i['path']=='bin/ack')==r['nativeIdentity']['ackSha256'],'native ACK identity differs')
   if baseline_toolchain is None:baseline_toolchain=nt
   require(nt==baseline_toolchain,'native toolchain inventory changed between matrix groups')
   for path,sha in r['harness'].items():require(digest(source(path))==sha,'harness does not match exact tested source: '+path)
   require(r['runners']['pc86']['adapterSha256']==digest(source('scripts/test-occam-bare-platforms.py')),'PC86 adapter differs from exact tested source')
   require(r['hostedCaseInput']=={'path':'cases.json','bytes':len(case_data),'sha256':digest(case_data)},'cases input receipt differs')
   if baseline_cases is None:baseline_cases=case_data
   require(case_data==baseline_cases,'case input changed between hosts')
   require(cases['capabilities']==caps and cases['targets']==caps['targets'],'input capabilities/target membership differs')
   fixtures={f['id']:f for f in cases['fixtures']};require(len(fixtures)==len(cases['fixtures'])==26,'fixture count/identity differs')
   encoded_fixtures=[]
   for f in fixtures.values():
    require(f['expectedOutput']==known_expected.get(f['id'],''),'fixture expected output differs from source oracle: '+f['id'])
    encoded_fixtures.append({**{k:v for k,v in f.items() if k!='files'},'files':{n:digest(t.encode()) for n,t in f['files'].items()}})
    if 'source' in f:
     original=source(f['source']['path']);require(digest(original)==f['source']['sha256'] and len(f['files'])==1 and next(iter(f['files'].values())).encode()==original,'source fixture mismatch: '+f['id'])
    elif f['id']=='integers':
     d=f['derivation'];original=source(d['path']).decode();before=d['replacement']['before'];after=d['replacement']['after']
     require(digest(original.encode())==d['sourceSha256'] and original.count(before)==1 and f['files']=={'main.c':original.replace(before,after)},'adapted C fixture mismatch')
    else:
     for n,t in f['files'].items():
      if f['id']=='hello':path='tests/wasm/hello.c'
      else:
       lang,basename=f['id'].split('-',1);ext=n.rsplit('.',1)[1]
       path='tests/wasm/'+lang+'/'+(basename+'.'+ext if n.startswith('main.') else n)
      require(source(path)==t.encode(),'console fixture differs from source: '+path)
   require(r['fixtures']==encoded_fixtures,'fixture identity receipts differ from input bytes')
   expected=[]
   for target in caps['targets']:
    d=catalog['targets'][target]
    for language in d['languages']:
     profile=d.get('languageProfiles',{}).get(language,'console')
     ff=[f for f in fixtures.values() if f['language']==language and f['profile']==profile]
     require(len(ff)==2,'not exactly two fixtures per declared language/profile')
     for f in ff:
      for opt in d['optimization']:
       expected.append({'target':target,'language':language,'profile':profile,'id':f['id'],'optimize':opt,'filename':'program'+d['extension'],'maxArtifactBytes':d['maxArtifactBytes']})
   expected_map=records(expected)
   require(cases['cells']==expected and r['expectedCells']==len(expected)==592,'expected matrix differs from source-derived Cartesian product')
   require(r['unsupportedLanguages']=={t:caps['targetDetails'][t].get('unsupportedLanguages',{}) for t in caps['targets']},'unsupported language exclusions differ')
   native=records(r['nativeCells']);require(set(native)==set(expected_map),'native membership differs')
   native_bytes={};retained=[];groups={'native':r['nativeCells'],**{h:e['cells'] for h,e in r['engines'].items()}};group_results={}
   for host,cells in groups.items():
    actual=records(cells);require(set(actual)==set(expected_map),'host matrix membership differs')
    counts=collections.Counter();excluded=collections.Counter();runners=collections.Counter();targets=collections.defaultdict(collections.Counter)
    raw_map=None
    if host!='native':
     e=r['engines'][host];raw=js(prefix+host+'-raw.json');raw_map=records(raw['cells'])
     require(set(raw_map)==set(expected_map) and raw['status']=='passed' and e['status']=='passed' and raw['engine']==e['engine'],'raw engine identity/membership/status differs')
     public_caps={**caps,'targetDetails':{t:{**{k:v for k,v in d.items() if k not in ('unsupportedLanguages','limitations')},'languageProfiles':d.get('languageProfiles',{})} for t,d in caps['targetDetails'].items()}}
     require(raw['capabilities']==public_caps and e['capabilities']==public_caps,'hosted public capabilities differ')
     if host=='node':
      proc=js(prefix+'node-process.json');require(proc['exitCode']==0 and proc['timedOut'] is False,'Node host process failed')
     else:
      obs=js(prefix+host+'-observation.json')
      require(obs==e['observation']==raw['observation'],'browser observation receipts differ')
      require(obs['externalRequests']==[] and obs['pageErrors']==[],'browser external requests/page errors')
      require(len(obs['workers'])==592 and len(set(obs['workers']))==1 and urlparse(obs['workers'][0]).path=='/package/worker.mjs' and urlparse(obs['workers'][0]).hostname=='127.0.0.1','dedicated worker evidence differs')
      require(e['mainThreadTimerTicks']>0 and raw['mainThreadTimerTicks']==e['mainThreadTimerTicks'],'browser responsiveness was not observed')
    for cell in cells:
     k=key(cell);context=browser+'/'+host+'/'+str(k);f=fixtures[cell['id']];runner=r['runners'][cell['target']]
     require(all(cell.get(x)==v for x,v in expected_map[k].items()),'cell metadata differs from expected matrix')
     art=cell['artifact'];expected_path=host+'/'+cell['target']+'/'+cell['id']+'-O'+str(cell['optimize'])+'/'+cell['filename']
     require(art['path']==expected_path,'unexpected retained artifact path')
     data=file_identity(prefix+art['path'],art);require(0<len(data)<=cell['maxArtifactBytes'],'artifact size outside capability')
     retained.append(art);counts['cells']+=1;counts['compiled']+=1;targets[cell['target']]['cells']+=1
     directory=prefix+str(pathlib.PurePosixPath(art['path']).parent)+'/'
     if host=='native':
      c=cell['compile'];require(c['exitCode']==0 and c['timedOut'] is False and c['status']=='passed','native compilation failed')
      require(c['command'][1:]==['-m'+cell['target'],'-O'+str(cell['optimize']),'-o',cell['filename'],*f['entrypoints']],'native compile command does not select cell')
      require(js(directory+'compile.json')==c,'retained native compile receipt differs')
      for n,t in f['files'].items():require(read(directory+n)==t.encode(),'retained native source file differs from fixture')
      native_bytes[k]=data
     else:
      require(cell['status']=='passed' and cell['stages'] and all(s['exitCode']==0 for s in cell['stages']),'hosted compilation/stage failure')
      require(all(s['program'] in caps['targetDetails'][cell['target']]['stages'] for s in cell['stages']),'stage outside advertised target closure')
      require(cell['byteComparison']=={'status':'passed','nativeSha256':native[k]['artifact']['sha256']} and data==native_bytes[k],'actual hosted artifact bytes differ from native')
      counts['nativeByteMatches']+=1;checks['hostedByteComparisons']+=1
      raw_cell=raw_map[k];require(base64.b64decode(raw_cell['artifactBase64'],validate=True)==data,'retained artifact differs from raw host output')
      require({x:v for x,v in raw_cell.items() if x!='artifactBase64'}=={x:v for x,v in cell.items() if x not in ('artifact','byteComparison','execution')},'raw compiler receipt differs from qualification')
      require(js(directory+'compile.json')=={x:v for x,v in cell.items() if x!='execution'},'retained hosted compile receipt differs')
     ex=cell['execution'];require(js(directory+'execution.json')==ex,'retained execution receipt differs')
     if ex['status']=='not-run':
      require(runner['status']=='unavailable' and ex['reason']==runner['reason']=='no execution runner qualified by this harness','unexpected execution exclusion')
      excluded[cell['target']]+=1;counts['executionsNotRun']+=1;targets[cell['target']]['notRun']+=1;continue
     require(ex['status']=='passed' and ex['runner']==runner['kind'] and runner['status']=='available','invalid runner/pass association')
     require(ex['timedOut'] is False and ex['stderr']=='','execution timed out or guest stderr was nonempty')
     expected_output=f['expectedOutput']+('\0' if runner.get('exitStatusByte') else '')
     require(ex['expectedOutput']==expected_output,'execution expected output differs from fixture')
     require(ex['guestExitStatusAvailable']==(not runner.get('guestExitStatusUnavailable',False)),'guest exit availability mislabeled')
     if ex['runner'] in ('dos86','dos386'):
      dos=directory+'dos-execution/';rawfiles={n:read(dos+n) for n in ex['files']}
      actual_names={n[len(dos):] for n in names if n.startswith(dos) and n!=dos+'execution.json'}
      require(actual_names==set(rawfiles),'DOS retained file membership differs')
      for n,rec in ex['files'].items():file_identity(dos+n,rec)
      require(js(dos+'execution.json')==ex,'nested DOS execution receipt differs')
      proc=js(dos+'host-process.json');require(proc==ex['runnerProcess'] and proc['exitCode']==ex['exitCode']==0 and proc['timedOut'] is False and not proc.get('error'),'DOS host process failed')
      require(bytes.fromhex(proc['stdoutHex'])==rawfiles['host-stdout.bin'] and bytes.fromhex(proc['stderrHex'])==rawfiles['host-stderr.bin'],'DOS host raw observations differ')
      require(rawfiles['RESULT.BIN']==b'\0\0' and ex['dosResultHex']==ex['expectedDosResultHex']=='0000','DOS guest exit was not zero')
      require(rawfiles['STDERR.TXT']==b'' and rawfiles['STDOUT.TXT'].replace(b'\r\n',b'\n')==expected_output.encode(),'DOS guest output differs')
      require(ex['stdoutHex']==rawfiles['STDOUT.TXT'].hex() and ex['stderrHex']==rawfiles['STDERR.TXT'].hex() and ex['stdout']==rawfiles['STDOUT.TXT'].decode() and ex['expectedOutputHex']==expected_output.encode().hex(),'DOS output receipt fields differ')
      require(rawfiles[runner['programName']]==data and ex['artifact']['sha256']==art['sha256'] and ex['artifact']['bytes']==art['bytes'],'DOS executed program differs from compiled artifact')
      for n,rec in ex['inputFiles'].items():require(n in rawfiles and len(rawfiles[n])==rec['bytes'] and digest(rawfiles[n])==rec['sha256'],'DOS input identity differs')
      for n,field in [('RUNNER.COM','launcherSha256'),('dosbox.conf','configurationSha256')]:require(digest(rawfiles[n])==ex[field],'DOS helper identity differs')
      require(ex['emulatorSha256']==runner['sha256'],'DOS emulator identity differs')
      if cell['target']=='msdos386':
       probe=rawfiles['DPMI.BIN'];require(rawfiles['DPMIOK.TXT']==b'READY\r\n' and 'DPMIFAIL.TXT' not in rawfiles and len(probe)==4 and probe[:2]==b'\0\0' and int.from_bytes(probe[2:],'little')&1,'DPMI startup/probe failed')
       require(ex['dpmiStartup']=={'markerHex':rawfiles['DPMIOK.TXT'].hex(),'probeHex':probe.hex(),'stdoutHex':rawfiles['DPMIOUT.TXT'].hex(),'failureMarkerPresent':False},'DPMI observation differs')
       require(digest(rawfiles['CWSDPMI.EXE'])==ex['cwsdpmiSha256'] and digest(rawfiles['DPMIPRB.COM'])==ex['dpmiProbeSha256'],'DPMI helper identity differs')
      require(ex['expectedExitCode']==0 and ex['errors']==[],'DOS expected exit/errors differ');checks['dosGuestExecutions']+=1
      normalized=rawfiles['STDOUT.TXT'].replace(b'\r\n',b'\n').decode()
     elif ex['runner']=='pc86-bios':
      boot=ex['bootObservation'];out=bytes.fromhex(boot['stdoutHex']);err=bytes.fromhex(boot['stderrHex'])
      match=re.fullmatch(rb'ACKBOOT\n\r\.*\n\rRunning\.\n\r(.*)\n\rHalted\.\n\r',out,re.S)
      require(match is not None and match.group(1).hex()==boot['bodyHex'],'PC86 boot/body/terminal bytes differ')
      require(boot['reachedBootTerminalLoop'] is True and boot['stoppedAfterBootLoop'] is True and boot['timedOut'] is False and boot['inputFlagsBefore']==boot['inputFlagsAfter'],'PC86 termination/input evidence differs')
      require(out.decode()==ex['stdout'] and err.decode()==ex['stderr'] and match.group(1).decode()==ex['guestStdout'],'PC86 execution fields differ from raw boot observation')
      require(ex['exitCode']==boot['exitCode']==-15 and ex['expectedExitCode'] is None and ex['guestExitStatusAvailable'] is False,'PC86 host termination mislabeled as guest exit')
      normalized=match.group(1).decode().replace('\n\r','\n');checks['pc86BootLoopExecutions']+=1
     else:
      require(ex['exitCode']==ex['expectedExitCode']==0,'ordinary runner exit failed')
      normalized=ex['stdout']
      if runner['normalizeCRLF']:normalized=normalized.replace('\r\n','\n')
      if runner.get('normalizeLFCR'):normalized=normalized.replace('\n\r','\n')
      require(ex['command'][:-1]==runner['command'] and ex['command'][-1].endswith('/targets/'+browser+'/'+art['path']),'execution command does not identify runner/artifact')
     require(normalized==expected_output==ex['normalizedOutput'],'independent output normalization/oracle differs')
     if 'interpreterLog' in ex:
      log=file_identity(prefix+ex['interpreterLog']['path'],ex['interpreterLog']).decode()
      require(ex['interpreterWarnings']==[int(x) for x in re.findall(r'^\(Warning (\d+),',log,re.M)] and ex['interpreterTrapWarnings']==log.count('(Warning): Trap occurred')==0,'EM interpreter warnings/traps differ')
      checks['emInterpreterLogs']+=1
     counts['executionsPassed']+=1;targets[cell['target']]['executionsPassed']+=1;runners[ex['runner']]+=1
     if ex['guestExitStatusAvailable']:counts['executionsWithGuestExitStatus']+=1
     else:counts['executionsWithoutGuestExitStatus']+=1
    context=browser+'/'+host
    for field in ('cells','compiled','nativeByteMatches','executionsPassed','executionsFailed','executionsNotRun'):
     require(r['summary'][host][field]==counts[field],'summary count differs from inspected cells: '+field)
    require(dict(excluded)=={'minix68k':28,'osx386':28,'osxppc':28,'pdpv7':24,'rpi':24},'execution exclusions differ')
    require(counts['cells']==592 and counts['executionsPassed']==460 and counts['executionsNotRun']==132,'actual cell/execution counts differ')
    require(targets['msdos86']['executionsPassed']==r['requiredDos86Executions']==24 and targets['msdos386']['executionsPassed']==r['requiredDos386Executions']==28,'required DOS execution count differs')
    group_results[host]={'counts':dict(counts),'executionExclusionsByTarget':dict(excluded),'executionRunners':dict(runners),'targets':{t:dict(v) for t,v in targets.items()}}
   context=browser
   if baseline_native is None:baseline_native=native_bytes
   else:
    require(native_bytes==baseline_native,'native reference artifact bytes changed between browser groups');checks['crossReportNativeByteComparisons']+=len(native_bytes)
   retained_identity={'fileCount':len(retained),'sha256':inventory(sorted(retained,key=lambda i:i['path']))}
   require(r['retainedArtifacts']==retained_identity,'retained artifact aggregate differs from rehashed files')
   result['reports'][browser]={'reportSha256':digest(report_data),'casesSha256':digest(case_data),'retainedArtifacts':retained_identity,'groups':group_results,
    'engineVersions':{h:e['engine'] for h,e in r['engines'].items()},'limitations':r['limitations']}
   checks['retainedMatrixArtifacts']+=len(retained)
  result['derivedCoverage']={'targets':len(caps['targets']),'languages':caps['languages'],
   'languageTargetPairs':len({(c['target'],c['language']) for c in expected}),'fixtures':len(fixtures),'optimizationLevels':sorted({c['optimize'] for c in expected}),
   'cellsPerHost':len(expected),'hostedEngines':['node','chromium','firefox','webkit'],
   'nativeReferenceGroups':3,'distinctCompilationColumnsIncludingNative':5,
   'retainedMatrixArtifactInstances':checks['retainedMatrixArtifacts'],'hostedArtifactsComparedByteForByteToNative':checks['hostedByteComparisons'],
   'executionPassesPerHost':460,'executionExclusionsPerHost':132,
   'exclusionsByTarget':{'minix68k':28,'osx386':28,'osxppc':28,'pdpv7':24,'rpi':24}}
  result['limitations']=[
   'This is retained-evidence verification, not a compiler or emulator rerun.',
   'The exact tested source is '+REV+'; no claim that these workflows ran on any other revision.',
   'Actual package and output artifact bytes were rehashed; native staging and runner identities are receipt-bound because their full executable inventories are not all retained in this ZIP.',
   'Execution passes are fixed-fixture checks in native runners, not execution inside browser engines.',
   'PC86 passes establish exact guest output and observed boot terminal loop with deliberate host SIGTERM; they do not supply a guest exit status. Z80bench also explicitly lacks guest exit status.',
   'The 132 cells without a qualified runner per host establish compilation and byte identity only, not execution success.'
  ]
 result['status']='passed';result['checks']=dict(checks)
try:main()
except Exception as error:result.update(status='failed',error=type(error).__name__+': '+str(error),checks=dict(checks))
pathlib.Path(a.output).write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({'status':result['status'],'output':a.output,'checks':result.get('checks'),'error':result.get('error')}))
raise SystemExit(0 if result['status']=='passed' else 1)
