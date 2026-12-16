#!/usr/bin/env python3
"""Prepare fresh frontend replay scripts with explicit paths; run no tests.

Original scripts in the evidence archive retain their historical constants.
Only copies in a new directory outside the source tree receive the requested
SDK/component paths. A transformation receipt records both original and new
script hashes. The caller runs the prepared scripts separately.
"""
import argparse
import hashlib
import io
import json
import lzma
from pathlib import Path
import subprocess
import tarfile

HERE=Path(__file__).resolve().parent
HEAD='5438a910a1ca77b0804aff93deb82351a95cc7e6'
TREE='0b593fd567e4838c912b55fb74fe3bb1d698533d'
SDK_HEAD='58095793a2a3d509ef2c5ce62856271aee976450'


def sha(data): return hashlib.sha256(data).hexdigest()


def require(test,message):
    if not test: raise ValueError(message)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--sdk',type=Path,required=True)
    p.add_argument('--components',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    source,sdk,components,out=(x.resolve() for x in (a.source,a.sdk,a.components,a.output))
    require(not out.exists() and all(not out.is_relative_to(x) for x in (source,sdk,components)),
            'output must be a new directory outside the source, SDK and component directories')
    actual=subprocess.check_output(['git','rev-parse','HEAD','HEAD^{tree}'],cwd=source).decode().splitlines()
    require(actual==[HEAD,TREE] and not subprocess.check_output(['git','status','--porcelain'],cwd=source),
            'use the clean, exact candidate checkout')
    receipt=json.loads((HERE/'em-float-int-local.json').read_bytes())
    archive=(HERE/receipt['archive']).read_bytes()
    require(sha(archive)==receipt['archiveSha256'],'retained archive digest')
    sdk_manifest=json.loads((sdk/'SOURCE.json').read_bytes())
    build=json.loads((components/'build-receipt.json').read_bytes())
    require(sdk_manifest['revision']==SDK_HEAD and sdk_manifest['host']=='linux-x86_64',
            'use the identified original Linux SDK')
    require(build['status']=='passed' and build['revision']==HEAD and build['sourceStatus']=='',
            'component build must name the clean candidate')
    interpreter=components/'staging/lib/ack/em_int'
    require(sha(interpreter.read_bytes())==build['tools']['em_int'],'component interpreter hash')
    for name in ('bin/ack','lib/ack/em_cemcom.ansi','lib/ack/cpp.ansi',
                 'lib/ack/em_opt','lib/ack/em_decode','lib/ack/em_ass','lib/ack/em_int','lib/ack/em_encode'):
        require(sha((sdk/name).read_bytes())==sdk_manifest['linuxRuntime']['sha256'][name],
                'installed SDK tool identity: '+name)
    prepared={}
    with tarfile.open(fileobj=io.BytesIO(lzma.decompress(archive))) as tar:
        originals={name:tar.extractfile('frontend/'+name).read() for name in (
            'run_frontend_controls.py','run_unmasked_controls.py')}
    replacements={
        "SDK = Path('/tmp/ack-float-int/sdk-unpack/ack')":'SDK = Path('+repr(str(sdk))+')',
        "CANDIDATE = Path('/tmp/ack-float-int/components/staging/lib/ack/em_int')":
            'CANDIDATE = Path('+repr(str(interpreter))+')',
        "BUILD = Path('/tmp/ack-float-int/components/build-receipt.json')":
            'BUILD = Path('+repr(str(components/'build-receipt.json'))+')'}
    for name,data in originals.items():
        text=data.decode()
        if name=='run_frontend_controls.py':
            for old,new in replacements.items():
                require(text.count(old)==1,'historical script constants differ')
                text=text.replace(old,new)
        compile(text,name,'exec')
        prepared[name]=text.encode()
    out.mkdir(parents=True,exist_ok=False)
    for name,data in prepared.items(): (out/name).write_bytes(data)
    result=dict(schemaVersion=1,status='prepared-only',source=str(source),head=HEAD,tree=TREE,
        sdk=str(sdk),components=str(components),output=str(out),
        sdkManifestSha256=sha((sdk/'SOURCE.json').read_bytes()),
        componentBuildReceiptSha256=sha((components/'build-receipt.json').read_bytes()),
        interpreterSha256=sha(interpreter.read_bytes()),originalArchiveSha256=sha(archive),
        scripts={name:dict(originalSha256=sha(originals[name]),preparedSha256=sha(data))
                 for name,data in prepared.items()},
        replacements=replacements,
        scope='No compiler, interpreter or test is executed. Historical evidence is unchanged. '
              'Run the prepared ordinary and unmasked scripts in order to produce new reports.')
    (out/'replay-preparation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
