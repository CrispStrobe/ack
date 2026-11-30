#!/usr/bin/env python3
"""Verify the preserved 987dd0ae evidence without rerunning its compiler/tests."""
import argparse,base64,gzip,hashlib,json,subprocess,zipfile
from pathlib import Path

REVISION='987dd0ae17e822c0c008e650fd22dc87b67a7a66'
def require(ok,message):
    if not ok:raise RuntimeError(message)
def sha(data):return hashlib.sha256(data).hexdigest()
def ihash(value):return sha(json.dumps(value,sort_keys=True,separators=(',',':')).encode())
def load(path):
    data=path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix=='.gz' else data)
def write(path,data):path.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
def git(repo,*args):return subprocess.check_output(['git','-C',str(repo),*args])
def git_inventory(repo,excluded):
    entries=[]
    for record in git(repo,'ls-tree','-r','-z',REVISION).split(b'\0'):
        if not record:continue
        spec,path=record.split(b'\t',1);mode,kind,oid=spec.decode().split();path=path.decode()
        if any(path==item or path.startswith(item+'/') for item in excluded):continue
        require(kind=='blob','unsupported Git source entry: '+path)
        entries.append((path,mode,oid))
    objects=sorted({oid for _,_,oid in entries})
    raw=subprocess.run(['git','-C',str(repo),'cat-file','--batch'],input=('\n'.join(objects)+'\n').encode(),stdout=subprocess.PIPE,check=True).stdout
    offset=0;blobs={}
    for expected in objects:
        end=raw.index(b'\n',offset);oid,kind,size=raw[offset:end].decode().split();size=int(size);offset=end+1
        require(oid==expected and kind=='blob','Git batch identity mismatch')
        blobs[oid]=raw[offset:offset+size];offset+=size+1
    require(offset==len(raw),'trailing Git batch data')
    files=[]
    for path,mode,oid in sorted(entries):
        data=blobs[oid]
        if mode=='120000':entry={'path':path,'mode':0o777,'type':'symlink','target':data.decode()}
        else:entry={'path':path,'mode':int(mode,8)&0o777,'type':'file','bytes':len(data),'sha256':sha(data)}
        files.append(entry)
    return files

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,required=True)
    parser.add_argument('--evidence',type=Path,default=Path(__file__).resolve().parent)
    args=parser.parse_args();out=args.evidence
    for entry in load(out/'preserved-inputs.json')['files']:
        raw=(out/entry['path']).read_bytes()
        if entry['encoding']=='gzip':raw=gzip.decompress(raw)
        require(len(raw)==entry['sourceBytes'] and sha(raw)==entry['sourceSha256'],'preserved input differs from snapshot: '+entry['path'])
    manifest=load(out/'package-manifest.json');source=manifest['source']
    require(source['revision']==REVISION and not source['dirty'] and source['changedPaths']==[],'package is not clean 987dd0ae')
    manifest_bytes=(out/'package-manifest.json').read_bytes();manifest_sha=sha(manifest_bytes)
    build=load(out/'build-receipt.json.gz')
    require(build['source']==source and build['manifestSha256']==manifest_sha,'build receipt identity mismatch')
    archive=(out/'ack-wasm-cpm.zip').read_bytes()
    require(sha(archive)==build['archive']['sha256'] and len(archive)==build['archive']['bytes'],'package ZIP differs from build receipt')
    with zipfile.ZipFile(out/'ack-wasm-cpm.zip') as z:
        names=z.namelist();require(len(names)==len(set(names)) and names==sorted(names),'ZIP duplicate/ordering mismatch')
        payload={name:z.read(name) for name in names}
        require(all(i.date_time==(1980,1,1,0,0,0) and i.create_system==3 and i.external_attr==(0o100644<<16) for i in z.infolist()),'package ZIP metadata mismatch')
    require(payload['manifest.json']==manifest_bytes,'manifest differs inside ZIP')
    package_files=[{'path':name,'bytes':len(data),'sha256':sha(data)} for name,data in sorted(payload.items())]
    package={'sha256':ihash(package_files),'files':package_files}
    require(manifest['files']==[i for i in package_files if i['path']!='manifest.json'],'manifest file inventory mismatch')
    fs=json.loads(payload[manifest['filesystem']]);fs_entries={item['path']:item for item in manifest['filesystemInventory']}
    require(len(fs['files'])==len(fs_entries)==manifest['filesystemFileCount'],'filesystem inventory count mismatch')
    for item in fs['files']:
        data=base64.b64decode(item['data'],validate=True);entry=fs_entries[item['path']]
        require(len(data)==entry['bytes'] and sha(data)==entry['sha256'],'filesystem payload mismatch: '+item['path'])
    write(out/'package-inventory.json',package)
    files=git_inventory(args.repo,manifest['sourceExcludedPaths'])
    require(len(files)==source['sourceFileCount'] and ihash(files)==source['sourceTreeSha256'],'pinned Git source inventory differs from qualified source')
    source_inventory={'method':'Reconstructed directly from committed Git blobs and modes; compared with qualified clean working-tree inventory',
        'repository':source['repository'],'revision':REVISION,'gitTree':git(args.repo,'rev-parse',REVISION+'^{tree}').decode().strip(),
        'sha256':ihash(files),'fileCount':len(files),'excludedPaths':manifest['sourceExcludedPaths'],'files':files}
    source_raw=(json.dumps(source_inventory,sort_keys=True,indent=2)+'\n').encode()
    (out/'source-inventory.json.gz').write_bytes(gzip.compress(source_raw,compresslevel=9,mtime=0))
    source_files={entry['path']:entry for entry in files}
    core_raw=gzip.decompress((out/'core/qualification.json.gz').read_bytes());core=json.loads(core_raw)
    require(core['status']=='passed' and core['package']==package and core['buildManifest']==manifest,'API qualification identity/status mismatch')
    expected_core_source={'repository':source['repository'],'revision':REVISION,'dirty':False,'changedPaths':[],
        'sha256':source['sourceTreeSha256'],'excludedPaths':manifest['sourceExcludedPaths']}
    require(core['compilerSource']==expected_core_source,'API compiler source mismatch')
    native=core['nativeToolchain']
    require(ihash(native['files'])==native['sha256'] and len(native['files'])==native['fileCount'],'native toolchain inventory mismatch')
    require(manifest['native']=={'ackSha256':core['nativeAck']['sha256'],'emuSha256':core['runner']['sha256'],
        'toolchainSha256':native['sha256'],'toolchainFileCount':native['fileCount']},'native compiler/runner identities mismatch')
    native_files={entry['path']:entry for entry in native['files']}
    require(native_files['bin/ack']['sha256']==core['nativeAck']['sha256'],'native driver hash mismatch')
    for name,item in fs_entries.items():
        require(native_files[name.removeprefix('/ack/')]['sha256']==item['nativeSha256'],'packaged filesystem native identity mismatch: '+name)
    cases=(out/'core/cases.json').read_bytes()
    require(sha(cases)==core['hostedCaseInput']['sha256'] and len(cases)==core['hostedCaseInput']['bytes'],'case input changed')
    with zipfile.ZipFile(out/'compiled-artifacts.zip') as z:
        require(len(z.namelist())==len(set(z.namelist())),'duplicate compiled artifact')
        artifacts={name:z.read(name) for name in z.namelist()}
    recorded_artifacts=load(out/'compiled-artifacts-inventory.json')['files']
    require(recorded_artifacts==[{'path':name,'bytes':len(data),'sha256':sha(data)} for name,data in sorted(artifacts.items())],'artifact archive/inventory mismatch')
    def artifact(record,prefix):
        name=prefix+record['path'];data=artifacts[name]
        require(len(data)==record['bytes'] and sha(data)==record['sha256'],'artifact bytes mismatch: '+name)
        return data
    def execution(cell):
        run=cell['run'];require(run['status']=='passed' and run['exitCode']==0 and not run['timedOut']
            and run['stderr']=='' and run['stdout'].replace('\r\n','\n')==run['expectedOutput'],'execution receipt does not support pass')
    native_refs={};retained=[]
    for cell in core['nativeCells']:
        key=(cell['id'],cell['optimize']);require(key not in native_refs,'duplicate native cell')
        require(cell['compile']['exitCode']==0 and not cell['compile']['timedOut'],'native compile did not pass')
        native_refs[key]=artifact(cell['artifact'],'core/');retained.append(cell['artifact']);execution(cell)
    require(len(native_refs)==29,'native matrix is incomplete')
    engine_summary={}
    for name,result in core['engines'].items():
        keys=set()
        for cell in result['cells']:
            key=(cell['id'],cell['optimize']);require(key in native_refs and key not in keys,'bad hosted cell')
            keys.add(key);require(cell['nativeByteIdentity'] and artifact(cell['artifact'],'core/')==native_refs[key],'hosted artifact does not match native')
            retained.append(cell['artifact']);execution(cell)
        require(keys==set(native_refs) and len(result['controls'])==62 and all(c['status']=='passed' for c in result['controls']),'hosted matrix/controls incomplete')
        engine_summary[name]={'engine':result['engine'],'cells':len(keys),'apiControls':len(result['controls'])}
    require(core['retainedArtifacts']=={'fileCount':len(retained),'sha256':ihash(sorted(retained,key=lambda item:item['path']))},'retained API artifact inventory changed')
    require(len(retained)==87 and set(engine_summary)=={'node','chromium'},'unexpected API execution matrix')
    require(all(c['status']=='rejected-as-required' for c in core['oracleControls']),'negative oracle control not rejected')
    def harness(hashes):
        for path,digest in hashes.items():require(source_files[path]['sha256']==digest,'harness hash differs from pinned source: '+path)
    ui_summary={}
    for suite in ('embedding','offline'):
        ui_summary[suite]={}
        for browser in ('chromium','firefox','webkit'):
            r=load(out/suite/browser/'qualification.json.gz')
            require(r['status']=='passed' and r['compilerSource']==source and r['package']==package,'UI source/package mismatch')
            require(r['nativeQualification']['sha256']==sha(core_raw) and r['cases']['sha256']==sha(cases),'UI oracle identity mismatch')
            harness(r['harness']);require(not r['network']['forbiddenRequests'] and not r['pageErrors'],'UI reported forbidden request/error')
            for cell in r['downloads']:
                require(cell['status']=='passed' and cell['nativeByteIdentity'] and artifact(cell['artifact'],f'{suite}/{browser}/')==native_refs[(cell['fixture'],0)],'UI download differs from native')
            require(len(r['downloads'])==7 and all(c['status']=='passed' for c in r['controls']),'UI controls/downloads incomplete')
            if suite=='offline':
                n=r['network'];require(n['listenerClosed'] and n['browserProcessRestarted'] and n['offlineModeTested'] and n['closedListenerConnectResult']!=0 and n['serverRequestsAfterShutdown']==0,'cold offline evidence incomplete')
                c=r['cache'];require(c['installed']==c['afterCompilation'] and c['unrelatedCachePreserved'] and c['readiness']['manifestSha256']==manifest_sha,'offline cache changed or has wrong manifest')
            ui_summary[suite][browser]={'engine':r['engine'],'downloads':len(r['downloads']),'controls':len(r['controls']),'workers':r['workers']['count']}
    pascal=load(out/'pascal-host/qualification.json.gz')
    require(pascal['status']=='passed' and pascal['compilerSource']==source and pascal['manifestSha256']==manifest_sha,'Pascal stage identity/status mismatch')
    require(pascal['harnessSha256']==source_files['tests/wasm/pascal-host.mjs']['sha256'],'Pascal harness identity mismatch')
    for asset in pascal['assets']:require(sha(payload[asset['path']])==asset['sha256'] and len(payload[asset['path']])==asset['bytes'],'Pascal stage asset mismatch')
    for case in pascal['cases']:
        require(case['status']=='passed' and sha(case['source'].encode())==case['sourceSha256'],'Pascal source/control mismatch')
        result=case['execution'];require(not result['timedOut'] and not result['aborted'] and result['crash'] is None,'Pascal control crashed/timed out')
        expected=case['expected'];require((result['exitCode']!=0 if expected['exit']=='nonzero' else result['exitCode']==expected['exit']),'Pascal exit code mismatch')
        if 'diagnostic' in expected:require(expected['diagnostic'] in result['stderr'],'Pascal diagnostic missing')
        artifact(case['artifact'],'pascal-host/')
    lifecycle={}
    for browser in ('chromium','firefox','webkit'):
        r=load(out/'lifecycle-initial'/(browser+'.json.gz'));require(r['compilerSource']==source and r['package']==package,'initial lifecycle identity mismatch')
        lifecycle[browser]={'status':r['status'],'engine':r['engine'],'error':r.get('error')}
    require(lifecycle['firefox']['status']=='failed','initial Firefox lifecycle failure must remain preserved')
    summary={'schemaVersion':1,'verificationStatus':'passed-for-preserved-core-online-offline-pascal-evidence','compilerSource':source,
        'sourceGitTree':source_inventory['gitTree'],'sourceInventory':{'path':'source-inventory.json.gz','contentInventorySha256':source['sourceTreeSha256'],'fileCount':len(files)},
        'package':{'archive':{'path':'ack-wasm-cpm.zip','bytes':len(archive),'sha256':sha(archive)},'manifestSha256':manifest_sha,
                   'inventorySha256':package['sha256'],'files':len(package_files),'bytes':sum(i['bytes'] for i in package_files),'filesystemPayloads':len(fs_entries)},
        'buildTools':build['nativeBuildTools'],'emscripten':manifest['toolchain'],'host':core['host'],
        'coreApi':{'status':'passed','nativeCells':len(native_refs),'engines':engine_summary,'outputCheckedExecutions':len(retained),
                   'nativeHostedByteComparisons':sum(len(r['cells']) for r in core['engines'].values()),'negativeOracleControls':len(core['oracleControls'])},
        'onlineEmbedding':ui_summary['embedding'],'coldOffline':ui_summary['offline'],
        'pascalStage':{'status':'passed','engine':pascal['engine'],'controls':len(pascal['cases']),'scope':pascal['scope']},
        'initialLifecycle':{'allEnginesPassed':False,'results':lifecycle,'note':'Original source-bound attempt: Firefox expected ready but observed same-version update-ready; later harness repair/results are separate evidence.'},
        'artifacts':{'archive':'compiled-artifacts.zip','files':len(artifacts),'apiComs':87,'onlineDownloads':21,'offlineDownloads':21,'pascalEMs':3},
        'limits':['This is local qualification, not the complete remote/native CI gate.',
                  'Desktop automation engines do not establish physical mobile/webview support.',
                  'The Pascal stage controls emit EM; they add no public target/runtime claim.',
                  'Initial lifecycle Firefox failure is retained and is not counted as a pass.',
                  'ZIP byte identity is checked against this build receipt; cross-build reproducibility is not inferred.']}
    summary['evidenceFiles']=[{'path':p.relative_to(out).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(out.rglob('*')) if p.is_file() and p.name not in {'verification-summary.json','index.json'}]
    write(out/'verification-summary.json',summary)
    index=[{'path':p.relative_to(out).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(out.rglob('*')) if p.is_file() and p.name!='index.json']
    write(out/'index.json',{'schemaVersion':1,'fileCount':len(index),'inventorySha256':ihash(index),'files':index})
    print(json.dumps({'status':summary['verificationStatus'],'revision':REVISION,'zipSha256':sha(archive),'manifestSha256':manifest_sha,'sourceFiles':len(files),'retainedArtifacts':len(artifacts),'evidenceFiles':len(index),'sourceSha256':source['sourceTreeSha256']}))
if __name__=='__main__':main()
