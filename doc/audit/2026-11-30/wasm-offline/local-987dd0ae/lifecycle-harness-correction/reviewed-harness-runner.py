import asyncio,hashlib,importlib.util,json,subprocess,sys
from pathlib import Path
from types import SimpleNamespace
root=Path('/tmp/ack-wasm-continuation-ce4696');sys.path.insert(0,str(root/'scripts'))
spec=importlib.util.spec_from_file_location('lifecycle',root/'scripts/test-wasm-offline-lifecycle.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
browser=sys.argv[1];executable=Path(sys.argv[2]) if len(sys.argv)>2 else None
args=SimpleNamespace(package=root/'.obj/wasm/extracted',cases=root/'.obj/wasm/check/cases.json',oracle_report=root/'.obj/wasm/check/qualification.json',output=root/'.obj/wasm/offline-lifecycle-harness-fix'/browser,browser=browser,browser_executable=executable,timeout=30,install_timeout=120)
args.output.mkdir(parents=True,exist_ok=True)
inventory=mod.embedding.package_inventory(args.package);refs,manifest=mod.embedding.read_oracles(args,inventory)
current=mod.embedding.source_metadata(root,excluded_paths=mod.embedding.SOURCE_EXCLUDED)
changed='scripts/test-wasm-offline-lifecycle.py'
assert current['revision']==manifest['source']['revision']
assert current['changedPaths']==['M '+changed],current['changedPaths']
old=subprocess.check_output(['git','show',current['revision']+':'+changed],cwd=root)
oldsha=hashlib.sha256(old).hexdigest();newsha=mod.sha256(root/changed)
baseline=[]
for entry in current['files']:
 baseline.append({**entry,'bytes':len(old),'sha256':oldsha} if entry['path']==changed else entry)
assert mod.embedding.inventory_hash(baseline)==manifest['source']['sourceTreeSha256']
report={'schemaVersion':1,'status':'running','qualificationMode':'reviewed-harness-only-source-delta','compilerSource':manifest['source'],'executedHarnessSource':mod.embedding.source_identity(current),'reviewedSourceDelta':[{'path':changed,'oldSha256':oldsha,'newSha256':newsha}],'package':inventory,'controls':[],'downloads':[],'serverRequests':[],'pageErrors':[],'limitations':['Same immutable package and matching native/API oracles from 987dd0ae; only the recorded lifecycle-harness correction differs in source. This is separate from a rebuilt clean-source qualification.'],'nativeQualification':{'path':str(args.oracle_report),'sha256':mod.sha256(args.oracle_report)},'cases':{'path':str(args.cases),'sha256':mod.sha256(args.cases)}}
try:
 asyncio.run(mod.qualify(args,refs,inventory,report))
 assert mod.embedding.package_inventory(args.package)==inventory
 assert mod.embedding.source_metadata(root,excluded_paths=mod.embedding.SOURCE_EXCLUDED)==current
 assert mod.sha256(args.oracle_report)==report['nativeQualification']['sha256']
 assert mod.sha256(args.cases)==report['cases']['sha256']
 for record in report['downloads']:
  output=args.output/record['artifact']['path']
  assert output.read_bytes()==refs[record['language']]['bytes']
  assert mod.sha256(output)==record['artifact']['sha256']
 report['status']='passed'
except Exception as error:
 report['status']='failed';report['error']=str(error);raise
finally:
 (args.output/'qualification.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({'browser':browser,'status':report['status'],'controls':len(report['controls']),'artifacts':len(report['downloads']),'receipt':str(args.output/'qualification.json')}),flush=True)
