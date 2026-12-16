#!/usr/bin/env python3
"""Retain audited CUI evidence, omitting all standalone/embedded core bytes."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
import io
import zipfile

def sha(data):
    return hashlib.sha256(data).hexdigest()

def is_core(name):
    base = PurePosixPath(name).name.lower()
    return base in ('core','int.core') or base.startswith(('core.','int.core.')) or base.endswith('.core')

def pointer(parts):
    return '/' + '/'.join(str(p).replace('~','~0').replace('/','~1') for p in parts)

def sanitize(value, omissions, parts=()):
    if isinstance(value,dict):
        for key in list(value):
            if key == 'filesHex':
                for filename in list(value[key]):
                    if is_core(filename):
                        payload = bytes.fromhex(value[key].pop(filename))
                        omissions.append({'jsonPointer':pointer(parts + (key,filename)),
                                          'bytes':len(payload),'sha256':sha(payload)})
            else:
                sanitize(value[key],omissions,parts+(key,))
    elif isinstance(value,list):
        for index,item in enumerate(value):
            sanitize(item,omissions,parts+(index,))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--audit',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    audit_data=a.audit.read_bytes()
    audit=json.loads(audit_data)
    if audit['status']!='passed': raise ValueError('original audit did not pass')
    h=hashlib.sha256()
    with a.archive.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    if h.hexdigest()!=audit['archiveSha256']: raise ValueError('original archive changed')
    if a.output.exists() and any(a.output.iterdir()): raise ValueError('use a fresh retention directory')
    a.output.mkdir(parents=True,exist_ok=True)
    compressed_audit=gzip.compress(audit_data,mtime=0)
    audit_name='em64-cui-wasm-artifact-audit.json.gz'
    (a.output/audit_name).write_bytes(compressed_audit)
    inventory,retained,standalone,embedded=[],[],[],[]
    with zipfile.ZipFile(a.archive) as z, tarfile.open(a.output/'em64-cui-wasm-reports.tar.xz','w:xz') as tar:
        for info in z.infolist():
            inventory.append({'path':info.filename,'bytes':info.file_size,'compressedBytes':info.compress_size,
                              'crc32':f'{info.CRC:08x}','externalAttributes':info.external_attr})
            if is_core(info.filename) and not info.is_dir():
                h=hashlib.sha256()
                with z.open(info) as f:
                    for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
                standalone.append({'archiveEntry':info.filename,'bytes':info.file_size,'sha256':h.hexdigest()})
        for name,record in sorted(audit['auditedEntries'].items()):
            if is_core(name): continue
            # Identical fixture bytes are already retained in the independently
            # verified native bundle. Keep the hosted native report, per-engine
            # results and package/build metadata without duplicating fixtures,
            # base64 payloads, or compiler/runner binaries.
            wanted = (name.endswith('em64-cui-native/qualification.json')
                      or ('em64-cui-hosts/' in name and name.endswith(('qualification.json','-raw.json')))
                      or name.endswith(('package/manifest.json','build-receipt.json')))
            if not wanted: continue
            original=z.read(name)
            if len(original)!=record['bytes'] or sha(original)!=record['sha256']:
                raise ValueError('audited entry changed: '+name)
            data,omissions=original,[]
            if name.endswith('.json'):
                value=json.loads(original)
                sanitize(value,omissions)
                if omissions:
                    value['_retention']={'originalArchiveEntry':name,'originalSha256':record['sha256'],
                                         'change':'Core dump bytes omitted after validation; unrelated result/output bytes preserved.',
                                         'omittedCorePayloads':len(omissions)}
                    data=(json.dumps(value,indent=2)+'\n').encode()
                    embedded.extend({'archiveEntry':name,**item} for item in omissions)
            target=a.output/'files'/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
            entry={'archiveEntry':name,'originalBytes':len(original),'originalSha256':sha(original),
                   'retainedBytes':len(data),'retainedSha256':sha(data),'byteIdenticalToOriginal':data==original,
                   'omittedCorePayloads':len(omissions)}
            retained.append(entry)
            info=tarfile.TarInfo(name)
            info.size=len(data); info.mode=0o644; info.mtime=0
            tar.addfile(info,io.BytesIO(data))
    invdata=(json.dumps(inventory,indent=2)+'\n').encode()
    (a.output/'em64-cui-wasm-zip-inventory.json.gz').write_bytes(gzip.compress(invdata,mtime=0))
    bundle=a.output/'em64-cui-wasm-reports.tar.xz'
    manifest={'status':'passed','scope':'Retention transformation after successful original per-case audit',
              'originalArtifact':audit['originalArtifact'],'originalArchiveSha256':audit['archiveSha256'],
              'originalAudit':{'file':audit_name,'bytes':len(compressed_audit),'sha256':sha(compressed_audit),
                               'uncompressedJsonSha256':sha(audit_data)},
              'bundle':{'name':bundle.name,'bytes':bundle.stat().st_size,'sha256':sha(bundle.read_bytes())},
              'retainedEntries':retained,'omittedStandaloneCores':standalone,'omittedEmbeddedCores':embedded,
              'sharedNativeFixtureBundle':audit['sharedNativeFixtureBundle'],
              'coreDumpBytesRetained':False,
              'notes':['Redacted reports are derived copies, not byte-identical originals.',
                       'All original per-case outputs and core integrity were checked before this transformation.',
                       'Original ZIP and download-tool responses are transient and must not be published.',
                       'Full source/run/artifact API records and the original audit accompany this bundle separately.']}
    (a.output/'em64-cui-wasm-retention.json.gz').write_bytes(gzip.compress((json.dumps(manifest,indent=2)+'\n').encode(),mtime=0))
    # Verify the retained tree and archive against the transformation receipt.
    with tarfile.open(bundle,'r:xz') as tar:
        members={m.name:m for m in tar.getmembers()}
        if set(members)!={r['archiveEntry'] for r in retained}: raise ValueError('retained bundle membership')
        for r in retained:
            if is_core(r['archiveEntry']): raise ValueError('standalone core retained')
            data=tar.extractfile(members[r['archiveEntry']]).read()
            if sha(data)!=r['retainedSha256'] or len(data)!=r['retainedBytes']: raise ValueError('retained bytes')
            if r['archiveEntry'].endswith('.json'):
                value=json.loads(data); check=[]; sanitize(value,check)
                if check: raise ValueError('embedded core retained')
    disk_members={p.relative_to(a.output/'files').as_posix() for p in (a.output/'files').rglob('*') if p.is_file()}
    if disk_members!={r['archiveEntry'] for r in retained}: raise ValueError('retained filesystem membership')
    for r in retained:
        if sha((a.output/'files'/r['archiveEntry']).read_bytes())!=r['retainedSha256']: raise ValueError('retained disk bytes')
    print(json.dumps({'retainedFiles':len(retained),'redactedReports':sum(not r['byteIdenticalToOriginal'] for r in retained),
                      'omittedStandaloneCores':len(standalone),'omittedEmbeddedCores':len(embedded),
                      'bundle':manifest['bundle'],'coreDumpBytesRetained':False},indent=2))

if __name__=='__main__': main()
