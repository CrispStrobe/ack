#!/usr/bin/env python3
"""Independent read-only review of the isolated exact-source Intel workflow."""
import argparse, ast, hashlib, json, pathlib, subprocess, yaml
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo',type=pathlib.Path,required=True)
p.add_argument('--output',type=pathlib.Path,required=True)
a=p.parse_args();sha=lambda b:hashlib.sha256(b).hexdigest()
SOURCE='ef95f1f1e092f2700339b171aa474db5e7d28e6e'
TREE='6981177a6beee1dd58b50bb9bcc356c81c610909'
BRANCH='ci/macos-intel-ef95-20261204'
def git(*args):return subprocess.check_output(['git','-C',str(a.repo),*args])
def parse(data):return yaml.load(data,Loader=yaml.BaseLoader)
assert git('rev-parse',SOURCE+'^{tree}').decode().strip()==TREE
names=git('diff','--name-only',SOURCE,'--').decode().splitlines()
assert len(names)==7 and all(n.startswith('.github/workflows/') and n.endswith('.yml') for n in names)
assert not git('ls-files','--others','--exclude-standard').strip()
workflow_path=a.repo/'.github/workflows/ccpp.yml';raw=workflow_path.read_bytes()
oldraw=git('show',SOURCE+':.github/workflows/ccpp.yml');old=parse(oldraw);new=parse(raw)
assert new['on']=={'push':{'branches':[BRANCH]}}
assert new['permissions']=={'contents':'read'} and new['env']==old['env']
assert set(new['jobs'])=={'build-macos'}
job=new['jobs']['build-macos'];before=old['jobs']['build-macos']
assert job['runs-on']=='macos-15-intel' and job['timeout-minutes']=='60'
assert 'if' not in job
assert new['name']!=old['name'] and new['concurrency']==old['concurrency']
steps=job['steps'];oldsteps=before['steps'];assert len(steps)==len(oldsteps)+3
assert steps[0]['uses']==oldsteps[0]['uses'] and steps[0]['with']=={'ref':SOURCE}
named={s.get('name'):s for s in steps if 'name' in s}
oldnamed={s.get('name'):s for s in oldsteps if 'name' in s}
unchanged=[]
for name,step in oldnamed.items():
    if name=='make':continue
    assert named[name]==step,name
    unchanged.append(name)
build=named['make'];assert build['shell']=='bash' and build['timeout-minutes']=='55'
text=build['run'];assert text.startswith('set -euo pipefail\n')
actual=text.split("<<'ACK_COMMANDS'\n",1)[1].split('\nACK_COMMANDS\n',1)[0].splitlines()
expected=oldnamed['make']['run'].rstrip('\n').splitlines()
assert actual==expected and len(actual)==21
assert 'bash -e -o pipefail -x' in text and '| tee ' in text
host=named['Verify and record clean pinned source and Intel macOS host']['run']
py=host.split("<<'PY'\n",1)[1].rsplit('\nPY',1)[0]
tree=ast.parse(py)
literals={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body
    if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('expected_commit','expected_tree')}
assert literals=={'expected_commit':SOURCE,'expected_tree':TREE}
assert 'refs/heads/'+BRANCH in py and 'RUNNER_TEMP' in py
for name in ['Preserve pinned source and Intel host receipt','Preserve build and regression command log']:
    step=named[name];assert step['if']=='always()' and step['with']['if-no-files-found']=='error'
    assert 'ef95f1f1' in step['with']['name'] and '4c9ee7a2' not in step['with']['name']
    assert '${{ runner.temp }}' in step['with']['path']
    assert step['uses'].startswith('actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9')
manual=[]
for name in names:
    if name.endswith('/ccpp.yml'):continue
    olddoc=parse(git('show',SOURCE+':'+name));newdoc=parse((a.repo/name).read_bytes())
    assert set(newdoc['on'])=={'workflow_dispatch'}
    assert {k:v for k,v in olddoc.items() if k!='on'}=={k:v for k,v in newdoc.items() if k!='on'}
    manual.append(name)
syntax=[]
for step in steps:
    if 'run' not in step:continue
    subprocess.run(['bash','-n'],input=step['run'].encode(),check=True)
    syntax.append(step.get('name'))
subprocess.run(['git','-C',str(a.repo),'diff','--check',SOURCE],check=True)
report={'schemaVersion':1,'status':'passed','scope':'Independent static/preflight review; no hosted execution claim',
    'source':SOURCE,'tree':TREE,'branch':BRANCH,'changedFiles':names,
    'workflowSha256':sha(raw),'originalWorkflowSha256':sha(oldraw),'orderedCommandsIdentical':actual,
    'unchangedOriginalNamedSteps':unchanged,'manualOnlyOtherWorkflows':manual,
    'bashSyntaxCheckedSteps':syntax,'embeddedHostPythonParses':True,
    'workflowOnlyOverlay':True,'exactSourceCheckoutPinned':True,'uniqueWorkflowConcurrency':True,
    'auditorSha256':sha(pathlib.Path(__file__).read_bytes()),
    'boundaries':['Original PR macOS job is separate and is not changed by this overlay.',
        'Positive execution claims require the later retained source/host, command log and diagnostic artifacts.',
        'A successful Intel macOS run cannot qualify Apple Silicon or automatically satisfy an original PR required check.']}
a.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
