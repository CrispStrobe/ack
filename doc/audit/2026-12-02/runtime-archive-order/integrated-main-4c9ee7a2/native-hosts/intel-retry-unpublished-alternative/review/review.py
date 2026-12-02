from pathlib import Path
import copy,gzip,hashlib,json,os,shlex,stat,subprocess,sys,yaml

REPO=Path('/workspace/scratch/ea3c7b80cb78/ack')
PREP=Path('/workspace/scratch/ea3c7b80cb78/macos-intel-retry-preparation')
OUT=Path('/workspace/scratch/ea3c7b80cb78/macos-intel-retry-review')
BASE='6df1088d7a900462bd31a48e5c67f5a37b7d962b'
SOURCE='4c9ee7a2d19df66f12568a034bdc3f3c14e91806'
PATH='.github/workflows/ccpp.yml'
EXPECTED_TREE='c7cb7280b4700a5fabf34d501ccfb9a06759c80e'
EXPECTED_BLOB='c919e1e85184841e00891fcd3d2df7ee3e9b16cb'

def require(value,message):
    if not value:
        raise AssertionError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def identity(path):
    data=path.read_bytes()
    return {'path':str(path),'bytes':len(data),'sha256':sha(data)}

def git(*args):
    return subprocess.check_output(['git','-C',str(REPO),*args])

def oid(kind,data):
    return hashlib.sha1(kind.encode()+b' '+str(len(data)).encode()+b'\0'+data).hexdigest()

def tree_hash(entries):
    root={}
    for path,(mode,value) in entries.items():
        cursor=root
        parts=path.split('/')
        for part in parts[:-1]:
            cursor=cursor.setdefault(part,{})
        cursor[parts[-1]]=(mode,value)
    def encode(node):
        result=[]
        for name,value in sorted(node.items(),key=lambda p:(p[0]+('/' if isinstance(p[1],dict) else '')).encode()):
            mode,digest=('40000',encode(value)) if isinstance(value,dict) else value
            result.append(mode.encode()+b' '+name.encode()+b'\0'+bytes.fromhex(digest))
        return oid('tree',b''.join(result))
    return encode(root)

base_data=git('show',BASE+':'+PATH)
candidate_data=(PREP/'tree'/PATH).read_bytes()
base=yaml.load(base_data,Loader=yaml.BaseLoader)
candidate=yaml.load(candidate_data,Loader=yaml.BaseLoader)
wrapper=(PREP/'make-wrapper.sh').read_bytes()
original=(PREP/'original-make.sh').read_bytes()
collector=(PREP/'collector.py').read_bytes()
collector_shell=(PREP/'collector-shell.sh').read_bytes()
base_job=base['jobs']['build-macos']
candidate_job=candidate['jobs']['build-macos']
original_step=next(s for s in base_job['steps'] if s.get('name')=='make')
require(original_step['run'].encode()==original,'baseline make block bytes')
require(len(original.splitlines())==17,'17 original commands')
require(sha(original)=='b0dcd2cc8c6220abde096b7459d347ea5e7af4f376c70b473178d26d7de6a00f','pinned original command hash')
make_step=next(s for s in candidate_job['steps'] if s.get('name')=='make')
require(make_step['run'].encode()==wrapper,'workflow/external wrapper identity')
start=b"cat > \"$ack_log_dir/commands.sh\" <<'ACK_INTEL_ORIGINAL_COMMANDS'\n"
require(wrapper.count(start)==1 and wrapper.count(b'\nACK_INTEL_ORIGINAL_COMMANDS\n')==1,'unambiguous command heredoc')
require(wrapper.split(start,1)[1].split(b'ACK_INTEL_ORIGINAL_COMMANDS\n',1)[0]==original,'embedded original command bytes')
collect_step=next(s for s in candidate_job['steps'] if s.get('name')=='Compress bounded Intel make diagnostics')
upload_step=next(s for s in candidate_job['steps'] if s.get('name')=='Preserve Intel make diagnostics')
require(collect_step['run'].encode()==collector_shell and collect_step['if']=='always()','always collector binding')
require(collector_shell==b"python3 - <<'ACK_INTEL_DIAGNOSTICS_PY'\n"+collector+b'ACK_INTEL_DIAGNOSTICS_PY\n','embedded collector bytes')
require(upload_step=={
    'name':'Preserve Intel make diagnostics','if':'always()',
    'uses':'actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9',
    'with':{'name':'ack-intel-make-diagnostics-${{ github.sha }}',
            'path':'${{ runner.temp }}/ack-intel-make/commands.sh\n${{ runner.temp }}/ack-intel-make/commands.log.gz\n${{ runner.temp }}/ack-intel-make/metadata.json\n',
            'if-no-files-found':'error','retention-days':'7'}},'exact diagnostic upload/action')
normalized=copy.deepcopy(candidate)
normalized_job=normalized['jobs']['build-macos']
require(normalized_job['timeout-minutes']=='60' and base_job['timeout-minutes']=='30','only intended timeout increase')
normalized_job['timeout-minutes']='30'
normalized_job['steps']=[s for s in normalized_job['steps'] if s.get('name') not in ('Compress bounded Intel make diagnostics','Preserve Intel make diagnostics')]
for step in normalized_job['steps']:
    if step.get('name')=='make':
        step['run']=original.decode()
require(normalized==base,'all preexisting workflow properties and ordered steps unchanged')
require(len(candidate_job['steps'])==12 and len(base_job['steps'])==10,'exactly two authored diagnostic steps')
make_index=next(i for i,s in enumerate(candidate_job['steps']) if s.get('name')=='make')
require(candidate_job['steps'][make_index+1:make_index+3]==[collect_step,upload_step],'diagnostic insertion order')

entries={}
for record in git('ls-tree','-r','-z',BASE).split(b'\0'):
    if record:
        left,name=record.split(b'\t',1)
        mode,kind,value=left.decode().split()
        entries[name.decode()]=(mode,value)
require(tree_hash(entries)==git('rev-parse',BASE+'^{tree}').decode().strip(),'independent complete baseline tree reconstruction')
blob=oid('blob',candidate_data)
require(blob==EXPECTED_BLOB,'candidate Git blob')
entries[PATH]=(entries[PATH][0],blob)
require(tree_hash(entries)==EXPECTED_TREE,'independent candidate tree reconstruction')
workflow_names=git('ls-tree','--name-only','-r',BASE,'.github/workflows').decode().splitlines()
other=[]
for name in workflow_names:
    if name==PATH:
        continue
    old=git('show',BASE+':'+name)
    physical=PREP/'tree'/name
    if physical.exists():
        require(physical.read_bytes()==old,'unchanged overlay workflow '+name)
    document=yaml.load(old,Loader=yaml.BaseLoader)
    require(set(document['on'])=={'workflow_dispatch'} and document['on']['workflow_dispatch'] in ('',None),'other workflow remains manual only')
    other.append({'path':name,'blob':entries[name][1],'sha256':sha(old),'unchanged':True})
require(len(other)==5,'five other unchanged workflows')

stub='''#!{python}
import json,os,sys
from pathlib import Path
log=Path(os.environ['ACK_CONTROL_INVOCATIONS'])
previous=log.read_text().splitlines() if log.exists() else []
entry={{'index':len(previous),'tool':Path(sys.argv[0]).name,'arguments':sys.argv[1:]}}
with log.open('a') as handle:
    handle.write(json.dumps(entry)+'\\n')
print('control stdout '+str(entry['index']),flush=True)
print('control stderr '+str(entry['index']),file=sys.stderr,flush=True)
raise SystemExit(23 if str(entry['index'])==os.environ.get('ACK_CONTROL_FAILURE_INDEX') else 0)
'''.format(python=sys.executable)
tee_stub='''#!{python}
from pathlib import Path
import sys
raw=sys.stdin.buffer.read()
Path(sys.argv[1]).write_bytes(raw)
sys.stdout.buffer.write(raw)
sys.stdout.buffer.flush()
raise SystemExit(29)
'''.format(python=sys.executable)
expected_commands=[shlex.split(line) for line in original.decode().splitlines()]
cases=[]
for name,fail,tee_failure,expected_exit,expected_count in (
    ('success',None,False,0,17),
    ('child-failure','2',False,23,3),
    ('tee-failure',None,True,29,17),
    ('child-and-tee-failure','2',True,23,3)):
    root=OUT/'controls'/name
    bins=root/'bin'
    bins.mkdir(parents=True,exist_ok=True)
    for tool in ('gmake','python3'):
        path=bins/tool
        path.write_text(stub)
        path.chmod(0o755)
    if tee_failure:
        path=bins/'tee'
        path.write_text(tee_stub)
        path.chmod(0o755)
    env=dict(os.environ,PATH=str(bins)+os.pathsep+os.environ['PATH'],RUNNER_TEMP=str(root/'runner-temp'),ACK_CONTROL_INVOCATIONS=str(root/'invocations.jsonl'))
    if fail is not None:
        env['ACK_CONTROL_FAILURE_INDEX']=fail
    else:
        env.pop('ACK_CONTROL_FAILURE_INDEX',None)
    result=subprocess.run(['/bin/bash','-e',str(PREP/'make-wrapper.sh')],cwd=root,env=env,capture_output=True,timeout=15)
    (root/'wrapper.stdout').write_bytes(result.stdout)
    (root/'wrapper.stderr').write_bytes(result.stderr)
    calls=[json.loads(line) for line in (root/'invocations.jsonl').read_text().splitlines()]
    require(result.returncode==expected_exit,name+' exact exit')
    require([[call['tool'],*call['arguments']] for call in calls]==expected_commands[:expected_count],name+' ordered commands and no later execution')
    generated=root/'runner-temp/ack-intel-make'
    require((generated/'commands.sh').read_bytes()==original,name+' retained original commands')
    captured=(generated/'commands.log').read_bytes()
    require(result.stdout==captured,name+' exact tee/raw capture')
    require(b'+ gmake\n' in captured and b'control stdout 0\n' in captured and b'control stderr 0\n' in captured,name+' trace/stdout/stderr retention')
    cases.append({'name':name,'status':'passed','expectedExit':expected_exit,'actualExit':result.returncode,'expectedCommandCount':expected_count,'actualCommandCount':len(calls),'followingCommandsSkipped':len(calls)<17,'wrapperStdout':identity(root/'wrapper.stdout'),'wrapperStderr':identity(root/'wrapper.stderr'),'commandLog':identity(generated/'commands.log'),'invocations':identity(root/'invocations.jsonl')})

collector_cases=[]
for label,raw in (
    ('small', (OUT/'controls/success/runner-temp/ack-intel-make/commands.log').read_bytes()),
    ('truncated',b'A'*(1024*1024)+b'M'*4096+b'T'*(15*1024*1024))):
    root=OUT/'collector-controls'/label
    logs=root/'ack-intel-make'
    logs.mkdir(parents=True,exist_ok=True)
    (logs/'commands.sh').write_bytes(original)
    (logs/'commands.log').write_bytes(raw)
    env=dict(os.environ,RUNNER_TEMP=str(root),GITHUB_SHA='local-shell-control-only',GITHUB_RUN_ID='0',GITHUB_RUN_ATTEMPT='0',GITHUB_JOB='local-control')
    result=subprocess.run(['/bin/bash','-e',str(PREP/'collector-shell.sh')],cwd=root,env=env,capture_output=True,timeout=15)
    (root/'collector.stdout').write_bytes(result.stdout)
    (root/'collector.stderr').write_bytes(result.stderr)
    require(result.returncode==0,label+' collector exit')
    meta=json.loads((logs/'metadata.json').read_bytes())
    compressed=(logs/'commands.log.gz').read_bytes()
    decoded=gzip.decompress(compressed)
    ranges=([{'offset':0,'bytes':len(raw)}] if label=='small' else [{'offset':0,'bytes':1024*1024},{'offset':1024*1024+4096,'bytes':15*1024*1024}])
    expected=b''.join(raw[item['offset']:item['offset']+item['bytes']] for item in ranges)
    require(decoded==expected,label+' exact retained ranges')
    require(meta['retained_ranges']==ranges and meta['raw_log_bytes']==len(raw) and meta['raw_log_sha256']==sha(raw),label+' raw identity/ranges')
    require(meta['retained_log_bytes']==len(decoded) and meta['retained_log_sha256']==sha(decoded) and meta['omitted_bytes']==len(raw)-len(decoded),label+' retained identity/omission')
    require(meta['truncated']==(label=='truncated') and meta['maximum_retained_bytes']==16*1024*1024,label+' explicit truncation bound')
    require(meta['compressed_bytes']==len(compressed) and meta['compressed_sha256']==sha(compressed),label+' gzip identity')
    require(meta['command_script_sha256']==sha(original) and meta['expected_compiled_source']==SOURCE,label+' source/script identity')
    collector_cases.append({'name':label,'status':'passed','rawBytes':len(raw),'retainedBytes':len(decoded),'omittedBytes':meta['omitted_bytes'],'metadata':identity(logs/'metadata.json'),'compressed':identity(logs/'commands.log.gz'),'stdout':identity(root/'collector.stdout'),'stderr':identity(root/'collector.stderr')})

require((PREP/'tree'/PATH).read_bytes()==candidate_data,'candidate unchanged during review')
report={'schemaVersion':1,'status':'passed','scope':'Independent static workflow/tree review and local Linux stub-shell/collector controls only; no ACK build, compiler regression, CI trigger, Git mutation or Mac execution.',
    'baselineCommit':BASE,'baselineTree':'afaec9933a4232f516fcd7e1b1d600913d4cf152','candidateTree':EXPECTED_TREE,'candidateBlob':blob,
    'candidate':identity(PREP/'tree'/PATH),'wrapper':identity(PREP/'make-wrapper.sh'),'originalCommands':identity(PREP/'original-make.sh'),'collectorPython':identity(PREP/'collector.py'),'collectorShell':identity(PREP/'collector-shell.sh'),
    'independentlyReconstructedLeaves':len(entries),'changedPaths':[PATH],'otherWorkflowBlobs':other,'compiledSource':SOURCE,'compiledSourceTree':'e27db8a8af3c55047fb039f924e5cc19737e8903',
    'originalCommandsPreserved':17,'originalAuthoredStepsPreserved':10,'addedAuthoredSteps':2,'timeoutMinutesBefore':30,'timeoutMinutesAfter':60,
    'checks':['Complete Git tree reconstructed in memory without writing Git objects.','Original workflow properties including source guard, runner, trigger, permissions and all ordered preexisting steps are unchanged except intended timeout/make wrapper.','Command heredoc exactly equals original 17-command source block.','Collector and shell scripts exactly match workflow-embedded bytes.','Pinned always upload retains only the command script, bounded compressed log and exact-range metadata.'],
    'shellVersion':subprocess.check_output(['/bin/bash','--version']).decode().splitlines()[0],'shellControls':cases,'collectorControls':collector_cases,
    'limits':['The unchanged source/host guard and actual terminal run/artifacts must still establish Intel macOS qualification.','Local command stubs do not build ACK or execute any original regression.','Complete raw logs are hashed but only declared prefix/tail ranges are retained above 16 MiB.','No arm64 or new source qualification is claimed by this preparation review.']}
(OUT/'review.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'candidateTree':EXPECTED_TREE,'candidateBlob':blob,'candidateSha256':sha(candidate_data),'originalCommandSha256':sha(original),'shellControls':[{k:c[k] for k in ('name','actualExit','actualCommandCount')} for c in cases],'collectorControls':[{k:c[k] for k in ('name','rawBytes','retainedBytes','omittedBytes')} for c in collector_cases],'report':str(OUT/'review.json')},indent=2))
