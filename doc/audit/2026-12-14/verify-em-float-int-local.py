#!/usr/bin/env python3
"""Verify retained local CFI/CFU evidence without building or running programs.

Run with --source pointing at an ACK Git checkout containing the fixed source
revision. The archive is read in memory, never extracted. Original paths and
receipt bodies stay unchanged. Omitted raw core/object bodies are not rechecked.
"""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
import hashlib
import io
import json
import lzma
from pathlib import Path, PurePosixPath
import re
import runpy
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
HEAD = '5438a910a1ca77b0804aff93deb82351a95cc7e6'
TREE = '0b593fd567e4838c912b55fb74fe3bb1d698533d'
OLD_SOURCE = '/workspace/scratch/3ce6032d9e53/ack/'
COMPONENTS = '/tmp/ack-float-int/components/'
SDK = '/tmp/ack-float-int/sdk-unpack/ack/'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(test, message):
    if not test: raise ValueError(message)


def verify_frontend(read, ordinary, unmasked, clean):
    all_files=json.loads(read('frontend/frontend-summary.json'))
    for path,entry in all_files['files'].items():
        data=read('frontend/'+path)
        require(len(data)==entry['bytes'] and sha(data)==entry['sha256'], 'frontend inventory '+path)
    require(ordinary['status']==unmasked['status']=='passed' and
            ordinary['candidateInterpreterSha256']==unmasked['candidateInterpreterSha256']==clean['tools']['em_int'],
            'frontend interpreter identity')
    require(sha(read('frontend/run_frontend_controls.py'))==ordinary['scriptSha256'] and
            sha(read('frontend/run_unmasked_controls.py'))==unmasked['scriptSha256'], 'frontend script identity')
    require(unmasked['ordinaryFrontendReceiptSha256']==sha(read('frontend/frontend.json')) and
            unmasked['componentBuildReceiptSha256']==sha(read('build/build-receipt.json')),
            'unmasked clean build binding')
    require(ordinary['sdkTools']==unmasked['sdkTools'] and
            all(clean['sdk']['linuxRuntime']['sha256'][key]==value for key,value in ordinary['sdkTools'].items()),
            'frontend installed tool identities')
    for name,checksum in ordinary['sdkInputs'].items():
        require(sha(read('sdk/inputs/'+name))==checksum,'frontend installed input '+name)
    models={'em22':(2,2),'em24':(2,4),'em44':(4,4)}
    totals=Counter()
    for label,report in (('ordinary',ordinary),('unmasked',unmasked)):
        rows=report['records']
        require(len({row['name'] for row in rows})==len(rows)==(102 if label=='ordinary' else 24),
                'frontend record set')
        cells=Counter()
        for row in rows:
            name,case=row['name'],row['case']
            prefix='frontend/'+name+'/'
            model=case['model']; word,pointer=models[model]
            opt='O1' if '-O1-' in name else 'O0'
            cells[model+'-'+opt]+=1
            signed=case['destinationType'] in ('int','long')
            width=word if case['destinationType'] in ('int','unsigned int') else 4
            value=Fraction(case['literal']); integer=int(value)
            expected=(integer % (1 << (width*8))).to_bytes(width,'little')
            require(case['destinationBytes']==width and case['expectedHex']==expected.hex() and
                    case['truncatedInteger']==str(integer) and
                    case['exactNumerator']==str(value.numerator) and case['exactDenominator']==str(value.denominator) and
                    case['expectedInstruction']==('cfi' if signed else 'cfu'), 'frontend numeric contract '+name)
            require(-(1 << (width*8-1)) <= integer < 1 << (width*8-1) if signed
                    else 0 <= integer < 1 << (width*8), 'out-of-range C result '+name)
            for path,item in row['inputs'].items():
                data=read(prefix+path)
                require(len(data)==item['bytes'] and sha(data)==item['sha256'], 'frontend file '+name+'/'+path)
            compiled=row['compiled']
            require(compiled['returncode']==0 and compiled['stdout']==compiled['stderr']=='',
                    'frontend compilation '+name)
            require(compiled['command']==[SDK+'bin/ack','-m'+model,'-'+opt,'-t','-+t','-o','program.out',
                                          'case.c']+(['mask.k'] if label=='unmasked' else []),
                    'frontend command '+name)
            image=read(prefix+'program.out')
            require(image[:2]==b'\xad\x0e' and image[8:12]==bytes((word,0,pointer,0)) and
                    int.from_bytes(image[2:4],'little')&1, 'frontend linked header '+name)
            wrong=row.get('wrongExpectedByte',False)
            answer=bytearray(expected)
            if wrong: answer[0]^=1
            source=read(prefix+'case.c').decode()
            require('expected[] = {'+','.join(str(n) for n in answer)+'};' in source and
                    f'result = ({case["destinationType"]})value;' in source and
                    f'volatile {case["sourceType"]} value = {case["literal"]}' in source,
                    'frontend source contract '+name)
            for suffix in (('k',) if opt=='O0' else ('k','m')):
                text=read(prefix+'case.'+suffix+'.e')
                require(sha(text)==row['decoded'][suffix]['sha256'], 'frontend decode hash '+name)
                lines=[line.strip() for line in text.decode().splitlines()]
                indices=[i for i,line in enumerate(lines) if line in ('cfi','cfu')]
                require(len(indices)==1 and lines[indices[0]]==case['expectedInstruction'] and
                        lines[indices[0]-2:indices[0]]==['loc '+str(case['sourceBytes']),'loc '+str(width)],
                        'frontend conversion instructions '+name)
            observed=row['observed'] if label=='ordinary' else row['candidate']
            expected_status=41 if wrong else 0
            require(observed['command']==[COMPONENTS+'staging/lib/ack/em_int','-n1000000',
                    '-mcandidate-messages.txt','program.out'] and observed['returncode']==expected_status and
                    observed['stdout']==observed['stderr']=='' and 'coreOmitted' not in observed,
                    'frontend candidate result '+name)
            require(sha(read(prefix+'candidate-messages.txt'))==observed['messagesSha256'],
                    'frontend message hash '+name)
            totals['candidateRuns']+=1
            totals['wrongByteControls' if wrong else 'validCandidateRuns']+=1
            if label=='unmasked':
                helper=read(prefix+'mask.e').decode()
                require(' loc 0\n sim\n ret 0' in helper and ' lim\n ret '+str(word) in helper and
                        'if (current_mask() != 0) return 91;' in source, 'explicit mask helper '+name)
                totals['unmaskedCandidateRuns']+=1
            if 'baseline' in row:
                old=row['baseline']; trap=label=='unmasked' and 'max-fraction' in name
                require(old['command']==[SDK+'lib/ack/em_int','-n1000000','-mbaseline-messages.txt','program.out']
                        and old['returncode']==int(trap) and old['stdout']=='', 'predecessor result '+name)
                require(sha(read(prefix+'baseline-messages.txt'))==old['messagesSha256'],
                        'predecessor message hash '+name)
                if trap:
                    require('trap "Conversion error" not caught' in old['stderr'] and
                            old['coreOmitted']['bytes']>0 and
                            re.fullmatch('[0-9a-f]{64}',old['coreOmitted']['sha256']), 'predecessor trap '+name)
                    totals['predecessorConversionTraps']+=1
                else:
                    require(old['stderr']=='' and 'coreOmitted' not in old, 'unexpected predecessor trap '+name)
                    totals['predecessorPasses']+=1
                totals['predecessorObservations']+=1
        require(cells=={model+'-'+opt:(17 if label=='ordinary' else 4) for model in models for opt in ('O0','O1')},
                'frontend model/optimization cells')
    require(dict(totals)==dict(candidateRuns=126,validCandidateRuns=120,wrongByteControls=6,
                unmaskedCandidateRuns=24,predecessorObservations=48,predecessorPasses=36,
                predecessorConversionTraps=12), 'frontend aggregates')
    for model in models:
        require(' loc 1336\n sim ' in read('frontend/'+model+'-c-startup.e').decode(), 'standard C startup mask')
    initial=json.loads(read('frontend/unmasked-frontend-initial.json'))
    diagnostic=json.loads(read('frontend/unmasked-baseline-diagnostic.json'))
    require(initial['status']=='running' and initial['records']==[] and
            initial['candidateInterpreterSha256']==clean['tools']['em_int'] and
            diagnostic['returncode']==1 and 'trap "Conversion error" not caught' in diagnostic['stderr'] and
            diagnostic['coreOmitted']['bytes']>0 and re.fullmatch('[0-9a-f]{64}',diagnostic['coreOmitted']['sha256']),
            'initial diagnostic-oracle correction evidence')
    return dict(totals,standardCStartupIgnoreMask=1336,standardCConversionErrorsMasked=True,
                unmaskedHelperChecksMaskBeforeCast=True,rawCoreBodiesRetained=False)


def verify(archive,source,native_path):
    native=runpy.run_path(str(native_path))
    @lru_cache(maxsize=None)
    def blob(path,revision=HEAD):
        return subprocess.check_output(['git','show',revision+':'+path],cwd=source)
    tree=subprocess.check_output(['git','rev-parse',HEAD+'^{tree}'],cwd=source).decode().strip()
    require(tree==TREE,'candidate Git tree')
    data=archive.read_bytes()
    with tarfile.open(fileobj=io.BytesIO(lzma.decompress(data))) as tar:
        members=tar.getmembers()
        require(len({m.name for m in members})==len(members) and all(m.isfile() and
            not PurePosixPath(m.name).is_absolute() and '..' not in PurePosixPath(m.name).parts and
            '\\' not in m.name and PurePosixPath(m.name).name!='int.core' for m in members), 'unsafe archive')
        payload={m.name:tar.extractfile(m).read() for m in members}
    read=lambda name:payload[name]
    manifest=json.loads(read('manifest.json'))
    require(manifest['head']==HEAD and manifest['tree']==TREE and manifest['rawCoreBodiesRetained'] is False
            and set(payload)==set(manifest['files'])|{'manifest.json'},'archive inventory')
    for name,item in manifest['files'].items():
        require(len(read(name))==item['bytes'] and sha(read(name))==item['sha256'],'archive file '+name)
    build=json.loads(read('build/build-receipt.json'))
    log=json.loads(read('build/build-log.json'))
    require(build['status']=='passed' and build['revision']==HEAD and build['sourceStatus']=='' and
            all(row['returncode']==0 and not row['stderr'] for row in log),'clean component build')
    require(build['sdk']==json.loads(read('sdk/SOURCE.json')),'installed SDK source manifest')
    sdk_audit=read('sdk/original-installed-sdk-audit.json')
    require(sdk_audit==blob('doc/audit/2026-12-14/em-cff-installed-sdk.json'),'prior original SDK audit')
    sdk_audit=json.loads(sdk_audit)
    package_manifest='sdk/ack-58095793a2a3d509ef2c5ce62856271aee976450-linux-x86_64.manifest.json'
    require(sha(read(package_manifest))==sdk_audit['package']['manifestSha256'] and
            build['sdk']['revision']==sdk_audit['source']['revision'], 'original SDK package manifest')
    for group in ('interpreterSourceFiles','optimizerSourceFiles'):
        for name,checksum in build[group].items(): require(sha(blob(name))==checksum,'build source '+name)
    for name,checksum in build['generatedFiles'].items():
        require(sha(read('build/generated/'+name))==checksum,'generated build input '+name)
    @lru_cache(maxsize=None)
    def input_bytes(path):
        if path.startswith(OLD_SOURCE): return blob(path[len(OLD_SOURCE):])
        require(path.startswith(COMPONENTS+'generated/'),'unrecognized original input path')
        return read('build/generated/'+path.rsplit('/',1)[1])
    objects=json.loads(read('build/object-inventory.json'))
    for path,item in objects.items():
        stamp=read(item['stamp']); require(sha(stamp)==item['stampSha256'],'object stamp')
        j=json.loads(stamp); command=j['command']
        require(command[command.index('-o')+1]==path and item['bytes']>0 and
                re.fullmatch('[0-9a-f]{64}',item['sha256']),'object fingerprint')
        require(sha(input_bytes(command[command.index('-o')-1]))==j['source'],'object source fingerprint')
        for name,checksum in j['headers'].items(): require(sha(input_bytes(name))==checksum,'object header fingerprint')
    links=[x['command'] for x in log if x['command'][0]=='gcc' and
           COMPONENTS+'staging/lib/ack/em_int' in x['command']]
    require(len(links)==1,'interpreter link command')
    sanitized=[x for x in links[0] if x.endswith('.o')]
    require(len(sanitized)==49 and '-fsanitize=undefined,float-cast-overflow' in links[0] and
            '-fno-sanitize-recover=all' in links[0],'sanitized interpreter linkage')
    for path in sanitized:
        command=json.loads(read(objects[path]['stamp']))['command']
        require('-fsanitize=undefined,float-cast-overflow' in command and
                '-fno-sanitize-recover=all' in command,'unsanitized interpreter unit')
    parser=json.loads(read('build/parser-provenance.json'))
    old_parser=json.loads(read('build/parser-original-receipt.json'))
    require(parser['originalArchive']==build['retainedParserArchive'] and
            sha(read('build/parser-original-receipt.json'))==parser['originalReceiptSha256'], 'parser receipt')
    require(sha(blob('doc/audit/2026-12-13/em64-ciu-local.tar.xz'))==parser['originalArchive']['sha256'],
            'original parser archive')
    for name,checksum in parser['grammarInputs'].items():
        require(sha(blob(name))==checksum==sha(read('build/parser-inputs/'+Path(name).name)) and
                any(k.endswith('/'+name) and v==checksum for k,v in old_parser['generationInputs'].items()),
                'retained parser grammar')
    for name,item in parser['reusedOutputs'].items():
        require(sha(read(item['retainedAs']))==item['sha256'] and
                any(k.endswith('/'+Path(name).name) and v==item['sha256']
                    for k,v in old_parser['generatedFiles'].items()),'retained generated parser')
    regression=json.loads(read('regression/qualification.json'))
    require(regression['sourceCheckout']['revision']==HEAD and regression['sourceCheckout']['dirty'] is False and
            regression['sourceCheckout']['changedPaths']==[],'clean regression source')
    # Native helper Git calls use the process cwd; temporarily choose the supplied
    # source checkout only for its immutable Git inventory, never for output.
    import os
    previous=Path.cwd()
    try:
        os.chdir(source)
        inventory,count=native['inventory'](HEAD)
    finally: os.chdir(previous)
    require(inventory==regression['sourceCheckout']['sha256'],'complete source inventory')
    qualification=native['verify_report'](regression,lambda name:read('regression/'+name),baseline=True)
    for name,value in build['tools'].items():
        if name!='cpp.ansi':
            require(regression['tools'][COMPONENTS+'staging/lib/ack/'+name]==value,'regression component tool')
    require(regression['tools'][SDK+'lib/ack/em_int']==build['sdk']['linuxRuntime']['sha256']['lib/ack/em_int'],
            'regression predecessor interpreter')
    ordinary=json.loads(read('frontend/frontend.json')); unmasked=json.loads(read('frontend/unmasked-frontend.json'))
    front=verify_frontend(read,ordinary,unmasked,build)
    bindings=json.loads(read('build/source-bindings.json'))
    differences={k:dict(ordinaryFrontendSha256=ordinary['interpreterSourceFiles'].get(k),
                       cleanBuildSha256=build['interpreterSourceFiles'].get(k))
                 for k in ordinary['interpreterSourceFiles'].keys()|build['interpreterSourceFiles'].keys()
                 if ordinary['interpreterSourceFiles'].get(k)!=build['interpreterSourceFiles'].get(k)}
    require(differences==bindings['sourceDifferences'] and set(differences)=={'util/int/stack.c'} and
            bindings['ordinaryFrontendOriginalBuildReceiptRetained'] is False and
            bindings['ordinaryFrontendBuildReceiptSha256']==ordinary['componentBuildReceiptSha256'],
            'historical frontend receipt limitation')
    old=read('build/stack-before-comment-update.c'); new=read('build/stack-clean.c')
    require(old==blob('util/int/stack.c','58095793a2a3d509ef2c5ce62856271aee976450') and
            new==blob('util/int/stack.c') and sha(old)==differences['util/int/stack.c']['ordinaryFrontendSha256'] and
            sha(new)==differences['util/int/stack.c']['cleanBuildSha256'],'comment-only source identities')
    require(old.replace(b'floating value. This preserves signalling NaNs until CFF applies its\n * explicit conversion policy. Keep floating shadow diagnostics intact.',
                        b'floating value. This preserves signalling NaNs until the conversion\n * applies its explicit policy. Keep floating shadow diagnostics intact.')==new,
            'historical frontend source difference is not comment-only')
    return dict(schemaVersion=1,status='passed',head=HEAD,tree=TREE,sourceInventorySha256=inventory,
        sourceFiles=count,archive=archive.name,archiveBytes=len(data),archiveSha256=sha(data),
        archiveMembers=len(payload),manifestSha256=sha(read('manifest.json')),
        regressionReportSha256=sha(read('regression/qualification.json')),
        buildReceiptSha256=sha(read('build/build-receipt.json')),
        buildRecipeSha256=sha(read('build/build_components.py')),
        interpreterSha256=build['tools']['em_int'],sanitizedInterpreterUnits=len(sanitized),
        objectFingerprintsChecked=len(objects),regression=qualification,frontend=front,
        historicalFrontendBinding=bindings,rawCoreBodiesRetained=False,
        verifierSha256=sha(Path(__file__).read_bytes()),nativeVerifierSha256=sha(native_path.read_bytes()),
        scope='Retained source, build inputs, fixture bytes, independent regression oracles/contracts and '
              'recorded frontend results verified. No build or interpreter execution is performed. Original '
              'core and object bodies are omitted and not rechecked. This is local component evidence, '
              'separate from complete installed-SDK, hosted/native-width and public browser qualification.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--archive',type=Path,default=HERE/'em-float-int-local.tar.xz')
    p.add_argument('--native-verifier',type=Path,default=HERE/'verify-em-float-int-native.py')
    a=p.parse_args()
    print(json.dumps(verify(a.archive.resolve(),a.source.resolve(),a.native_verifier.resolve()),indent=2))


if __name__=='__main__': main()
