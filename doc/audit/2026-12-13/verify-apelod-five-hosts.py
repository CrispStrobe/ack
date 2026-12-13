#!/usr/bin/env python3
"""Verify the final apelod five-host archive receipts at the frozen source revision."""

import argparse, datetime, gzip, hashlib, json, pathlib, stat, subprocess, zipfile

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=pathlib.Path, required=True)
parser.add_argument('--work', type=pathlib.Path, required=True, help='Original API JSON records, five ZIPs and extracted reports')
parser.add_argument('--output-dir', type=pathlib.Path, required=True, help='New or empty destination for the retained audit files')
args=parser.parse_args()
ROOT=args.repo.resolve()
WORK=args.work.resolve()
DEST=args.output_dir.resolve()
DEST.mkdir(parents=True,exist_ok=True)
HEAD='720a039eedeb062d4ffa9d570bc9e973cda91be8'
CHECKOUT='5ed1f9d9d198e6f91f1e7df930e996a2db2fb0bc'
TREE='aaa144e84518bcb991c2d6fdb934cbe548d176fe'
RUN=49139960892
PROFILES={
 'linux-lp64':('probe (ubuntu-24.04, lp64, gcc, --sanitize)','lp64',8,8,True),
 'macos-arm64':('probe (macos-15, lp64, clang)','lp64',8,8,False),
 'macos-x86_64':('probe (macos-15-intel, lp64, clang)','lp64',8,8,False),
 'windows-llp64':('probe (windows-latest, llp64, gcc)','llp64',4,8,False),
 'wasm32':('probe (ubuntu-24.04, wasm32, emcc, --sanitize)','wasm32',4,4,True),
}
ARTIFACT_PREFIXES={
 'linux-lp64':'ack-widths-ubuntu-24.04-lp64',
 'macos-arm64':'ack-widths-macos-15-lp64',
 'macos-x86_64':'ack-widths-macos-15-intel-lp64',
 'windows-llp64':'ack-widths-windows-latest-llp64',
 'wasm32':'ack-widths-ubuntu-24.04-wasm32',
}
LIMIT_CASE='declared-emission-outside-file'
def digest(data):return hashlib.sha256(data).hexdigest()
def read(path):return json.loads(path.read_text())
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
source=read(WORK/'candidate-original.json');merge=read(WORK/'merge-original.json')
assert source['sha']==HEAD and merge['sha']==CHECKOUT
assert source['tree']['sha']==merge['tree']['sha']==TREE
assert HEAD in {p['sha'] for p in merge['parents']}
workflow=read(WORK/'workflow-original.json');jobs_record=read(WORK/'jobs-original.json')
artifacts_record=read(WORK/'artifacts-original.json')
assert workflow['id']==RUN and workflow['head_sha']==HEAD and workflow['event']=='pull_request'
assert workflow['status']=='completed' and workflow['conclusion']=='success'
jobs={j['name']:j for j in jobs_record['jobs']}
artifacts={a['id']:a for a in artifacts_record['artifacts']}
assert len(jobs_record['jobs'])==len(jobs)==len(PROFILES)
assert len(artifacts_record['artifacts'])==len(artifacts)==len(PROFILES)
assert set(jobs)=={spec[0] for spec in PROFILES.values()}
source_paths=('scripts/test-apelod.py','util/amisc/apelod.c','h/out.h')
source_hashes={p:digest(subprocess.check_output(['git','show',HEAD+':'+p],cwd=ROOT)) for p in source_paths}
workflow_hashes={p:digest(subprocess.check_output(['git','show',HEAD+':'+p],cwd=ROOT)) for p in ('.github/workflows/host-widths.yml','.github/workflows/ccpp.yml')}
result={'schemaVersion':1,'verifiedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':'passed',
 'scope':'Downloaded-artifact verification of the final apelod PE32 component on the five configured host profiles. Source hashes, exact CI checkout tree, original archive digests, independently specified output bytes and diagnosed refusals are bound to this run. No host converter or PE executable is executed by this audit.',
 'source':{'publishedHead':HEAD,'syntheticMergeCheckout':CHECKOUT,'identicalCompleteTree':TREE,'base':merge['parents'][0]['sha'],'sourceSha256':source_hashes,'workflowSha256':workflow_hashes},
 'workflow':{key:workflow[key] for key in ('id','name','head_sha','head_branch','status','conclusion','event','run_attempt','html_url')},
 'profiles':{},'downloads':{}}
reports={};raw_profiles={};checks_by_profile={}
for profile,(job_name,model,long_bytes,pointer_bytes,sanitized) in PROFILES.items():
 job=jobs[job_name]
 assert job['run_id']==RUN and job['status']=='completed' and job['conclusion']=='success'
 if 'head_sha' in job:assert job['head_sha'] in (HEAD,CHECKOUT)
 meta=read(WORK/(profile+'-artifact-original.json'))
 final_meta=artifacts[meta['id']]
 # The connector's artifact wrapper omits REST's informational node_id.
 # Every retained field must match; no other missing REST field is allowed.
 assert set(meta)<=set(final_meta) and set(final_meta)-set(meta)<={'node_id'}
 assert all(final_meta[key]==value for key,value in meta.items())
 assert meta['workflow_run']['id']==RUN and meta['workflow_run']['head_sha']==HEAD
 assert meta['name']==ARTIFACT_PREFIXES[profile]+'-'+CHECKOUT
 zip_path=WORK/(profile+'.zip');raw_zip=zip_path.read_bytes()
 assert len(raw_zip)==meta['size_in_bytes'] and 'sha256:'+digest(raw_zip)==meta['digest']
 with zipfile.ZipFile(zip_path) as z:
  members=z.infolist();names=[i.filename for i in members]
  assert len(names)==len(set(names))
  file_names=set();entry_hashes={}
  for info in members:
   path=pathlib.PurePosixPath(info.filename)
   assert not path.is_absolute() and '..' not in path.parts and not stat.S_ISLNK(info.external_attr>>16)
   if info.is_dir():continue
   file_names.add(info.filename)
   data=z.read(info)
   assert (WORK/profile/info.filename).read_bytes()==data
   entry_hashes[info.filename]={'bytes':len(data),'sha256':digest(data)}
  assert file_names=={str(p.relative_to(WORK/profile)) for p in (WORK/profile).rglob('*') if p.is_file()}
  report_bytes=z.read('apelod.json');width_bytes=z.read('host-widths.json')
 report=json.loads(report_bytes);width=json.loads(width_bytes);checks=report['checks']
 assert report['status']=='passed' and report['model']==model and report['sanitized']==sanitized
 assert report['mode']=='component' and report['source_unchanged'] and report['converter_unchanged']
 assert report['source_sha256']==source_hashes and report['count']==len(checks)==73
 assert width['passed'] and width['model']==model and width['exit']==0
 assert width['measured']['int']==4 and width['measured']['long']==long_bytes and width['measured']['pointer']==pointer_bytes
 assert checks[LIMIT_CASE]['diagnostic']==('truncated object data.' if long_bytes==8 else 'object extent exceeds the host file-position limit.')
 assert all(c['returncode'] in (0,1) for c in checks.values())
 accepted={name:c for name,c in checks.items() if c['returncode']==0}
 refused={name:c for name,c in checks.items() if c['returncode']==1}
 assert len(accepted)==26 and len(refused)==47
 assert all(c['output_sha256']==c['expected_sha256'] for c in accepted.values())
 assert all(c['output_preserved'] for c in refused.values())
 result['profiles'][profile]={
  'jobId':job['id'],'jobUrl':job['html_url'],'conclusion':job['conclusion'],
  'runner':report['runner'],'compiler':report['compiler'],'model':model,'fatalUbsan':sanitized,
  'measuredWidths':{key:width['measured'][key] for key in ('int','long','pointer')},
  'reportSha256':digest(report_bytes),'widthReportSha256':digest(width_bytes),
  'sourceHashesMatchQualifiedTree':True,'converterHashesReportedByCi':report['converter_sha256'],
  'passedCases':len(checks),'exactOutputs':len(accepted),'diagnosedRefusals':len(refused),
  'allRefusalsPreserveExistingOutput':True,'declaredExtentLimit':checks[LIMIT_CASE],
 }
 result['downloads'][profile]={'id':meta['id'],'name':meta['name'],'bytes':len(raw_zip),'sha256':digest(raw_zip),'apiDigestVerified':True,'workflowRunId':RUN,'workflowHead':HEAD,'checkoutRevision':CHECKOUT,'safeMembersAndExtractedFilesVerified':len(file_names)}
 reports[profile]=report;checks_by_profile[profile]=checks
 raw_profiles[profile]={'artifact':meta,'apelod':report,'zipEntries':entry_hashes}
reference=checks_by_profile['linux-lp64']
normalized={}
for profile,checks in checks_by_profile.items():
 assert set(checks)==set(reference)
 for name,c in checks.items():
  assert c['input_sha256']==reference[name]['input_sha256'] and c['input_size']==reference[name]['input_size']
  if name!=LIMIT_CASE:assert c==reference[name],(profile,name,c,reference[name])
 normal=json.loads(json.dumps(checks))
 normal[LIMIT_CASE]['diagnostic']='declared object extent exceeds host range or available input'
 normalized[profile]=normal
assert all(c==normalized['linux-lp64'] for c in normalized.values())
common={name:c for name,c in reference.items() if name!=LIMIT_CASE}
result['comparison']={'profiles':5,'passedCasesEach':73,'totalPassedCases':365,'identicalCommonCaseDictionaries':72,'commonDictionarySha256':digest(canonical(common)),'identicalNormalizedCaseDictionaries':73,'normalizedDictionarySha256':digest(canonical(normalized['linux-lp64'])),'allFixtureInputsIdenticalAcrossProfiles':True,'modelSpecificCase':LIMIT_CASE,'normalization':'Only the diagnosed reason for the deliberately oversized declared object extent differs. All other fields, fixture hashes and output-preservation observations match exactly.','long32Behavior':'Refuses the declared extent before narrowing it to a host file position.','lp64Behavior':'The declared extent fits long but exceeds the actual file; refuses it as truncated.','exactOutputCasesEach':26,'diagnosedPreservingRefusalsEach':47}
raw={'sourceCommit':source,'syntheticMergeCommit':merge,'workflow':workflow,'jobs':jobs_record,'artifacts':artifacts_record,'profiles':raw_profiles}
raw_bytes=json.dumps(raw,indent=2).encode()+b'\n'
raw_gzip=gzip.compress(raw_bytes,mtime=0);raw_path=DEST/'apelod-five-hosts-reports.json.gz'
assert not raw_path.exists(),'Refusing to overwrite an existing report archive'
raw_path.write_bytes(raw_gzip)
result['rawReports']={'filename':raw_path.name,'bytes':len(raw_gzip),'sha256':digest(raw_gzip),'uncompressedSha256':digest(raw_bytes)}
result['limits']=['Component converter hashes are retained from CI; executable binaries are not included in these report artifacts and were not replayed by this audit.','This audit does not establish native Windows PE execution, full compiler build acceptance or installed SDK qualification; those are separate gates.','The Linux-only /dev/full write-failure case and predecessor controls are separate from this 73-case cross-host matrix.','The frozen rc1 release candidate remains 31da8062 and is not qualified for new source by these observations.']
result['verifier']={'filename':'verify-apelod-five-hosts.py','sha256':digest(pathlib.Path(__file__).read_bytes())}
path=DEST/'apelod-five-hosts.json'
assert not path.exists(),'Refusing to overwrite an existing audit'
path.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'status':result['status'],'profiles':5,'checks':365,'receipt':str(path),'receiptSha256':digest(path.read_bytes()),'rawReports':str(raw_path),'artifacts':{k:v['id'] for k,v in result['downloads'].items()}},indent=2))
