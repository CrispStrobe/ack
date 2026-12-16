#!/usr/bin/env python3
"""Recheck retained CUI observations without retaining or replaying core bytes."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
from urllib.parse import urlsplit, parse_qsl

def need(condition,message):
    if not condition: raise ValueError(message)

def sha(data): return hashlib.sha256(data).hexdigest()

def is_core(name):
    base=PurePosixPath(name).name.lower()
    return base in ('core','int.core') or base.startswith(('core.','int.core.')) or base.endswith('.core')

def core_expected(c):
    return c['expectStatus']==1 and not c['expectStderrEmpty'] and c.get('expectStderrIncludes') in {
        'Illegal odd or zero argument','Illegal instruction','Divide by 0','Integer overflow','Conversion error'}

def scan(value):
    if isinstance(value,dict):
        need('file_uri' not in value, 'transient file reference retained')
        for key,item in value.items():
            if key=='filesHex': need(not any(is_core(name) for name in item), 'core payload retained')
            scan(item)
    elif isinstance(value,list):
        for item in value: scan(item)
    elif isinstance(value,str):
        for url in re.findall(r'https?://[^\s"<>]+',value):
            parts=urlsplit(url)
            names={key.lower() for key,_ in parse_qsl(parts.query)}
            need(not names.intersection({'sig','signature','token','access_token','x-amz-signature','x-goog-signature','skoid','sktid'}),
                 'signed download URL retained')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory',type=Path,default=Path(__file__).parent)
    p.add_argument('--native-bundle',type=Path)
    p.add_argument('--output',type=Path)
    a=p.parse_args(); root=a.directory
    audit_compressed=(root/'em64-cui-wasm-artifact-audit.json.gz').read_bytes()
    audit_bytes=gzip.decompress(audit_compressed)
    audit=json.loads(audit_bytes)
    retain=json.loads(gzip.decompress((root/'em64-cui-wasm-retention.json.gz').read_bytes()))
    scan(audit); scan(retain)
    need(audit['status']==retain['status']=='passed','input audit status')
    need(retain['originalAudit']['bytes']==len(audit_compressed) and retain['originalAudit']['sha256']==sha(audit_compressed),'compressed audit digest')
    need(retain['originalAudit']['uncompressedJsonSha256']==sha(audit_bytes),'original audit digest')
    need(retain['originalArchiveSha256']==audit['archiveSha256'] and retain['originalArtifact']==audit['originalArtifact'], 'original archive binding')
    need(retain['sharedNativeFixtureBundle']==audit['sharedNativeFixtureBundle'],'shared native descriptor binding')
    bundle=root/retain['bundle']['name']
    need(bundle.stat().st_size==retain['bundle']['bytes'] and sha(bundle.read_bytes())==retain['bundle']['sha256'],'retained bundle digest')
    native_path=a.native_bundle or root/retain['sharedNativeFixtureBundle']['file']
    need(native_path.stat().st_size==retain['sharedNativeFixtureBundle']['bytes']
         and sha(native_path.read_bytes())==retain['sharedNativeFixtureBundle']['sha256']
         =='046010f2cea2986028989a5596f77bdeffb05496604a6a3fafdd120b84441f64','shared native bundle digest')
    with tarfile.open(native_path,'r:xz') as t:
        shared=json.load(t.extractfile('long64/em64-cui/qualification.json'))
        shared_fixtures={f['name']:f for f in shared['fixtures']}
        for f in shared_fixtures.values():
            for kind in ('source','compact','image'):
                need(sha(t.extractfile('long64/em64-cui/'+f[kind]).read())==f[kind+'Sha256'],'shared native file hash')
    records={r['archiveEntry']:r for r in retain['retainedEntries']}
    need(len(records)==len(retain['retainedEntries'])==10,'retained file coverage')
    original_entries=audit['auditedEntries']
    data={}; raw_data={}
    with tarfile.open(bundle,'r:xz') as t:
        members=t.getmembers()
        need(len(members)==len(records) and {m.name for m in members}==set(records),'bundle membership')
        for m in members:
            need(m.isfile() and '..' not in PurePosixPath(m.name).parts and not PurePosixPath(m.name).is_absolute(),'unsafe retained member')
            need(not is_core(m.name),'standalone core retained')
            raw=t.extractfile(m).read(); r=records[m.name]
            need(len(raw)==r['retainedBytes'] and sha(raw)==r['retainedSha256'],'retained member digest')
            need(r['originalSha256']==original_entries[m.name]['sha256'] and r['originalBytes']==original_entries[m.name]['bytes'],'original member digest')
            identical=r['retainedBytes']==r['originalBytes'] and r['retainedSha256']==r['originalSha256']
            need(r['byteIdenticalToOriginal'] is identical and identical is (r['omittedCorePayloads']==0),'report modification scope')
            value=json.loads(raw); scan(value); data[m.name]=value; raw_data[m.name]=raw
            if not identical:
                need(value['_retention']=={'originalArchiveEntry':m.name,'originalSha256':r['originalSha256'],
                     'change':'Core dump bytes omitted after validation; unrelated result/output bytes preserved.',
                     'omittedCorePayloads':r['omittedCorePayloads']},'redacted report receipt')
            else:
                need('_retention' not in value,'unexpected unchanged-report retention marker')
    def find(suffix):
        found=[n for n in data if n==suffix or n.endswith('/'+suffix)]
        need(len(found)==1,'missing/nonunique member: '+suffix)
        return found[0]
    native_name=find('em64-cui-native/qualification.json')
    native=data[native_name]
    build_root=PurePosixPath(native_name).parent.parent
    manifest_name=str(build_root/'package/manifest.json')
    receipt_name=str(build_root/'build-receipt.json')
    need(manifest_name in data and receipt_name in data,'package and receipt coverage')
    manifest=data[manifest_name]; receipt=data[receipt_name]
    need(sha(raw_data[manifest_name])==audit['package']['manifestSha256']
         and manifest['source']==audit['package']['source'],'retained package identity')
    need(receipt['manifestSha256']==audit['package']['manifestSha256']
         and receipt['source']==manifest['source'],'retained build receipt identity')
    need(native['status']=='passed' and native['sourceCheckout']==native['sourceAtEnd'],'hosted native status/source')
    need(native['runtimeCases']==shared['runtimeCases'],'hosted/shared runtime expectations differ')
    need({f['name']:f for f in native['fixtures']}==shared_fixtures,'hosted/shared fixture dictionaries differ')
    expected={c['name']:c for c in native['runtimeCases']}
    need(len(expected)==792,'runtime cases')
    omissions={(r['archiveEntry'],r['jsonPointer']):r for r in retain['omittedEmbeddedCores']}
    need(len(omissions)==len(retain['omittedEmbeddedCores'])==2232,'omitted core occurrence count')
    engines={}
    for browser in ('chromium','firefox','webkit'):
        host_name=find('em64-cui-hosts/'+browser+'/qualification.json')
        host=data[host_name]
        need(host['status']=='passed' and host['package']==audit['package'],'host identity')
        want={'node',browser} if browser=='chromium' else {browser}
        need(set(host['engines'])==want,'engine set')
        for name,result in host['engines'].items():
            raw_name=find('em64-cui-hosts/'+browser+'/'+name+'-raw.json')
            raw_result=data[raw_name]
            need({k:v for k,v in raw_result.items() if k!='_retention'}==result,'raw/qualification result mismatch')
            need(result['status']=='passed' and result['package']==audit['package'] and result['engine']['name']==name,'engine identity')
            rows={r['name']:r for r in result['cases']}
            need(len(rows)==len(result['cases'])==792 and set(rows)==set(expected),'engine case coverage')
            cores=0
            for index,row in enumerate(result['cases']):
                e=expected[row['name']]
                need(row['model']==e['model'] and row['artifactSha256']==e['imageSha256'],'case identity')
                if e['model']=='em24':
                    need(row['status']=='refused-as-required' and row['executed'] is False and row['code']=='UNSUPPORTED_OPTION','EM24 refusal')
                    continue
                need(row['status']=='passed' and row['executed'] is True and row['exitCode']==e['expectStatus']
                     and row['stdoutHex']==e['expectStdoutHex'] and row['runner']==audit['package']['runner']
                     and row['manifestSha256']==audit['package']['manifestSha256'],'case outcome')
                diagnostic=bytes.fromhex(row['stderrHex']).decode(errors='replace')
                need((not diagnostic)==e['expectStderrEmpty'],'case diagnostic presence')
                if 'expectStderrIncludes' in e: need(e['expectStderrIncludes'] in diagnostic,'case diagnostic content')
                need(row['filesHex']=={},'returned file bytes retained')
                pointers=((host_name,f'/engines/{name}/cases/{index}/filesHex/int.core'),(raw_name,f'/cases/{index}/filesHex/int.core'))
                if core_expected(e):
                    cores+=1
                    need(f'(Fatal error) program.out: trap "{e["expectStderrIncludes"]}" not caught' in diagnostic,'wrong retained fatal trap shape')
                    for key in pointers:
                        need(key in omissions and omissions[key]['bytes']>0 and re.fullmatch('[0-9a-f]{64}',omissions[key]['sha256']),'missing omitted-core provenance')
                    need(omissions[pointers[0]]['sha256']==omissions[pointers[1]]['sha256']
                         and omissions[pointers[0]]['bytes']==omissions[pointers[1]]['bytes'],'duplicated core provenance mismatch')
                else:
                    need(all(key not in omissions for key in pointers),'unexpected core omission')
            need(cores==audit['engines'][name]['verifiedCoreDumps']==279,'core validation count')
            need(result['summary']=={'executedCases':517,'refusedEm24Cases':275,'controls':4},'engine summary')
            controls={c['name']:c['status'] for c in result['controls']}
            wanted={'oracle-rejects-wrong-status-and-bytes','oracle-rejects-missing-corrupt-or-extra-core-and-wrong-trap',
                    'fresh-state-after-interpreter-refusal','fresh-files-and-repeat-on-one-runner'}
            need(len(result['controls'])==4 and set(controls)==wanted and set(controls.values())=={'passed'},'engine controls')
            if name!='node':
                obs=result['observations']
                need(not obs['externalRequests'] and not obs['pageErrors'] and result['mainThreadTimerTicks']>0
                     and len(obs['workers'])>=517 and len(set(obs['workers']))==1
                     and re.fullmatch(r'http://127\.0\.0\.1:[0-9]+/package/em-worker\.mjs',obs['workers'][0]),'retained browser observations')
                need(result['engine']['playwrightVersion']=='1.62.0','retained browser tool version')
            engines[name]={**result['summary'],'originalCoreValidations':cores}
    result={'status':'passed','retainedFiles':10,'engines':engines,'caseObservations':3168,'executedFixtureObservations':2068,
            'refusedEm24Observations':1100,'omittedEmbeddedCoreOccurrences':2232,'coreDumpBytesRetained':False,
            'scope':'Offline recheck of retained source/image identities, expectations, outcomes and explicit core-omission provenance.',
            'limitation':'Core contents were validated against the original artifact before omission; this replay does not revalidate omitted core bytes.'}
    if a.output: a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
