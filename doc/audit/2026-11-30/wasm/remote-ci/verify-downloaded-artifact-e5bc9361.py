#!/usr/bin/env python3
"""Independently verify the downloaded e5bc9361 Wasm qualification artifact."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import stat
import subprocess
import sys
import time
import zipfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=Path, help='ACK repository root; otherwise discovered with Git from this script location')
parser.add_argument('--copy-package', type=Path, help='optional destination for the independently verified inner compiler ZIP')
options = parser.parse_args()
anchor = options.root.resolve() if options.root else Path(__file__).resolve().parent
try:
    ROOT = Path(subprocess.check_output(['git', '-C', str(anchor), 'rev-parse', '--show-toplevel'], text=True).strip()).resolve()
except (subprocess.CalledProcessError, OSError) as error:
    parser.error('cannot discover the ACK repository; supply --root: ' + str(error))
if options.root and options.root.resolve() != ROOT:
    parser.error('--root must name the repository root, not a subdirectory')
OUT = ROOT / '.obj/wasm/remote-ci'
DELIVERY = OUT / 'wasm-ci-e5bc9361'
BUNDLE = DELIVERY / 'wasm'
PACKAGE = BUNDLE / 'package'
CHECK = BUNDLE / 'check'
EXPECTED_REVISION = 'e5bc93612715136cf468a62a9aa6f9636b0ef435'
EXPECTED_TREE = '72f717fdcf27fcae54e542d210c14286c053cf6c'
EXPECTED_SOURCE_HASH = '7b2e0fe53c3731412cdef5f1cbcefb32eecd7acdebd88197dcd06dc0f4d92dc1'
EXPECTED_OUTER_HASH = '82d28b74448cce583e35849725d19f5f9b9af54cbd947f723baf7d6b8e8d157c'
sys.path.insert(0, str(ROOT / 'scripts'))
from brickwright_provenance import source_metadata


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_identity(path):
    data = path.read_bytes()
    try:
        label = path.relative_to(ROOT).as_posix()
    except ValueError:
        label = str(path.resolve())
    return {'path': label, 'bytes': len(data), 'sha256': digest(data)}


def inventory_hash(entries):
    return digest(json.dumps(entries, sort_keys=True, separators=(',', ':')).encode())


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def load(path):
    return json.loads(path.read_text())


def safe_relative(name):
    p = PurePosixPath(name)
    return bool(name) and not p.is_absolute() and ':' not in p.parts[0] and '\\' not in name and all(
        part not in ('', '.', '..') for part in name.split('/'))


def extract_provider(path, destination):
    # Validate every name/type and CRC before writing any downloaded member.
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        names = [entry.filename for entry in infos]
        require(len(names) == 94 == len(set(names)), 'provider ZIP entry count/uniqueness')
        require(all(safe_relative(entry.filename) and not entry.is_dir()
                    and not stat.S_ISLNK(entry.external_attr >> 16) for entry in infos),
                'unsafe provider ZIP member')
        require(archive.testzip() is None, 'provider ZIP CRC failure')
        require(not destination.is_symlink(), 'provider extraction destination is a symlink')
        destination.mkdir(parents=True, exist_ok=True)
        for entry in infos:
            target = destination / entry.filename
            require(target.resolve().is_relative_to(destination.resolve()), 'provider extraction escapes destination')
            require(not target.is_symlink(), 'provider extraction target is a symlink')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(entry))


def zip_check(path, destination, expected_count, normalized=False):
    records = []
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        names = [entry.filename for entry in infos]
        require(len(names) == expected_count == len(set(names)), 'ZIP entry count/uniqueness')
        require(archive.testzip() is None, 'ZIP CRC failure')
        if normalized:
            require(names == sorted(names), 'inner ZIP entries not sorted')
        for entry in infos:
            require(safe_relative(entry.filename) and not entry.is_dir(), 'unsafe ZIP path')
            mode = entry.external_attr >> 16
            require(not stat.S_ISLNK(mode), 'ZIP symlink')
            if normalized:
                require(entry.date_time == (1980, 1, 1, 0, 0, 0), 'inner ZIP timestamp')
                require(mode & 0o7777 == 0o644, 'inner ZIP mode')
                require(entry.compress_type == zipfile.ZIP_DEFLATED, 'inner ZIP compression')
            data = archive.read(entry)
            target = destination / entry.filename
            require(target.is_file() and not target.is_symlink(), 'missing extracted ZIP entry')
            require(target.read_bytes() == data, 'ZIP/extracted bytes differ: ' + entry.filename)
            records.append({'path': entry.filename, 'bytes': len(data), 'sha256': digest(data)})
    actual = sorted(p.relative_to(destination).as_posix() for p in destination.rglob('*') if p.is_file())
    require(actual == sorted(names), 'ZIP/extracted inventory differs')
    return {'archive': file_identity(path), 'entryCount': len(records), 'crc': 'passed',
            'safeUniqueNames': True, 'extractedByteIdentity': True,
            'normalizedContainer': normalized, 'files': records}


def main():
    receipt = {'schemaVersion': 2, 'status': 'running',
               'repositoryRoot': str(ROOT), 'downloadedDirectory': str(DELIVERY),
               'invocation': [sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]],
               'scope': 'Downloaded distribution/receipt verification and independent local execution of the 21 downloaded target artifacts; no hosted compiler rerun.',
               'artifactProvider': {'repository': 'CrispStrobe/ack', 'runId': 46418533000, 'jobId': 141847366144,
                   'artifactId': 15378655067, 'apiDigestReportedByParent': 'sha256:' + EXPECTED_OUTER_HASH},
               'verifier': file_identity(Path(__file__).resolve())}
    try:
        provider_path = OUT / 'wasm-artifact-metadata-e5bc9361.json'
        provider = load(provider_path)
        require(provider['id'] == 15378655067 and provider['workflow_run']['id'] == 46418533000,
                'provider artifact/run identity')
        require(provider['workflow_run']['head_sha'] == EXPECTED_REVISION and
                provider['workflow_run']['head_branch'] == 'main' and
                provider['name'] == 'ack-wasm-c-cpm-' + EXPECTED_REVISION,
                'provider source/branch/name identity')
        require(provider['digest'] == 'sha256:' + EXPECTED_OUTER_HASH and
                provider['size_in_bytes'] == 1397646, 'provider digest/size metadata')
        receipt['artifactProvider']['metadata'] = file_identity(provider_path)
        outer = OUT / 'ack-wasm-ci-e5bc9361.zip'
        require(digest(outer.read_bytes()) == EXPECTED_OUTER_HASH, 'provider digest mismatch')
        require(outer.stat().st_size == 1397646, 'provider archive byte count')
        extract_provider(outer, DELIVERY)
        receipt['providerArchive'] = zip_check(outer, DELIVERY, 94)
        receipt['innerArchive'] = zip_check(BUNDLE / 'ack-wasm-cpm.zip', PACKAGE, 29, True)
        package_files = receipt['innerArchive']['files']
        manifest = load(PACKAGE / 'manifest.json')
        build = load(BUNDLE / 'build-receipt.json')
        qualification = load(CHECK / 'qualification.json')
        receipt['inputs'] = [file_identity(p) for p in (
            PACKAGE / 'manifest.json', BUNDLE / 'build-receipt.json', CHECK / 'qualification.json',
            CHECK / 'cases.json', CHECK / 'negative-controls.json', CHECK / 'node-raw.json',
            CHECK / 'node-process.json', CHECK / 'browser-console.json', DELIVERY / 'wasm-build.log')]
        require(qualification['status'] == 'passed', 'qualification status')
        require(qualification['buildManifest'] == manifest, 'qualification/manifest mismatch')
        require(manifest['files'] == [x for x in package_files if x['path'] != 'manifest.json'], 'manifest package inventory')
        require(qualification['package']['files'] == package_files, 'qualification package inventory')
        require(qualification['package']['sha256'] == inventory_hash(package_files), 'package inventory hash')
        require(build['manifestSha256'] == digest((PACKAGE / 'manifest.json').read_bytes()), 'build manifest hash')
        require(build['archive']['sha256'] == receipt['innerArchive']['archive']['sha256'] and
                build['archive']['bytes'] == receipt['innerArchive']['archive']['bytes'], 'build archive identity')
        source = source_metadata(ROOT, excluded_paths=tuple(manifest['sourceExcludedPaths']))
        source_claim = {'repository': source['repository'], 'revision': source['revision'],
            'sourceTreeSha256': source['sha256'], 'dirty': source['dirty'],
            'changedPaths': source['changedPaths'], 'sourceFileCount': len(source['files'])}
        require(source['revision'] == EXPECTED_REVISION and source['sha256'] == EXPECTED_SOURCE_HASH,
                'current source is not the exact qualified candidate')
        require(not source['dirty'] and source['changedPaths'] == [], 'current source not clean')
        require(len(source['files']) == 7651, 'integrated source inventory count')
        require(source_claim == manifest['source'] == build['source'], 'source manifest/build mismatch')
        require({k:v for k,v in source.items() if k != 'files'} == qualification['compilerSource'], 'qualification/local source mismatch')
        tree = subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], cwd=ROOT, text=True).strip()
        require(tree == EXPECTED_TREE, 'Git tree identity')
        receipt['source'] = {**source_claim, 'gitTree': tree, 'sourceExcludedPaths': source['excludedPaths'],
                             'currentLocalSourceMatches': True}
        for name in ('ack.mjs', 'runtime.mjs', 'worker.mjs'):
            require((PACKAGE / name).read_bytes() == (ROOT / 'wasm' / name).read_bytes(), 'runtime source mismatch')
        require((PACKAGE / 'ACK-Copyright.txt').read_bytes() == (ROOT / 'Copyright').read_bytes(), 'ACK notice mismatch')
        require(manifest['toolchain']['emscriptenVersion'] == '4.0.23' and
                manifest['toolchain']['compilerSourceRevision'] == '7a5d93b50f6a3a35e85a0d2fc9e667b8498e6aed', 'SDK pin')
        require(manifest['capabilities'] == {'languages':['c'],'targets':['cpm'],'optimization':[0,1]}, 'capability scope')
        require(len(manifest['stages']) == 8, 'eight child stages required')
        commands = build['wasmCommands']
        compile_commands = [c for c in commands if '-c' in c]
        link_commands = [c for c in commands if '-o' in c and c[c.index('-o')+1].endswith('.mjs')]
        require(len(compile_commands) == 259 and len(link_commands) == 9, 'build command counts')
        require({Path(c[c.index('-o')+1]).name for c in link_commands} ==
                {d['module'] for d in [manifest['driver'], *manifest['stages'].values()]}, 'linked module inventory')
        receipt['build'] = {'compileCommands': len(compile_commands), 'moduleLinks': len(link_commands),
                            'totalCommands': len(commands), 'toolchain': manifest['toolchain'],
                            'nativeBuildTools': build['nativeBuildTools'], 'manifestHashMatches': True}
        native_inventory = qualification['nativeToolchain']
        require(inventory_hash(native_inventory['files']) == native_inventory['sha256'], 'native inventory hash')
        require(len(native_inventory['files']) == native_inventory['fileCount'] == manifest['native']['toolchainFileCount'] == 118,
                'native file count')
        require(native_inventory['sha256'] == manifest['native']['toolchainSha256'], 'native manifest identity')
        require(manifest['native']['ackSha256'] == qualification['nativeAck']['sha256'] and
                manifest['native']['emuSha256'] == qualification['runner']['sha256'], 'CI oracle identities')
        native_map = {f['path']: f for f in native_inventory['files']}
        require(native_map['bin/ack']['sha256'] == qualification['nativeAck']['sha256'], 'native ACK inventory identity')
        filesystem = load(PACKAGE / 'filesystem.json')
        virtual = manifest['filesystemInventory']
        require(len(filesystem['files']) == len(virtual) == manifest['filesystemFileCount'] == 38, 'virtual file count')
        virtual_map = {f['path']: f for f in virtual}
        require(len(virtual_map) == 38, 'duplicate virtual paths')
        virtual_verified = []
        for item in filesystem['files']:
            path = item['path']
            require(path.startswith('/ack/') and safe_relative(path[5:]) and path in virtual_map, 'virtual path')
            data = base64.b64decode(item['data'], validate=True)
            expected = virtual_map[path]
            require(len(data) == expected['bytes'] and digest(data) == expected['sha256'], 'decoded virtual data mismatch')
            require(expected['nativeSha256'] == native_map[path[5:]]['sha256'], 'virtual native-data inventory mismatch')
            if not path.endswith('.a'):
                require(expected['nativeSha256'] == expected['sha256'], 'nonarchive data changed')
            virtual_verified.append(expected)
        receipt['virtualFilesystem'] = {'files': virtual_verified, 'fileCount': 38,
            'decodedBytes': sum(f['bytes'] for f in virtual_verified), 'allContentHashesMatch': True,
            'nativeHashesMatchCIInventory': True,
            'nativeSourceBytesAvailable': False,
            'limitation': 'CI native installation and emulator binaries are not included in the provider artifact; their inventory/hash claims can be cross-checked internally but not rehashed from downloaded native binaries.'}
        fixture_files = {
            'hello': {'main.c': (ROOT/'tests/wasm/hello.c').read_bytes()},
            'integers': {'main.c': (ROOT/'tests/wasm/integers.c').read_bytes()},
            'multiple': {p.relative_to(ROOT/'tests/wasm/multiple').as_posix():p.read_bytes()
                         for p in sorted((ROOT/'tests/wasm/multiple').rglob('*')) if p.is_file()},
            'changed-source': {'main.c': b'#include <stdio.h>\nint main(void) { puts("ACK fresh instance"); return 0; }\n'},
        }
        expected_outputs = {'hello':'ACK wasm C/CPM\n', 'integers':'CP/M sum=21 factorial=720 wrap=0\n',
                            'multiple':'multiple files: 22\n','changed-source':'ACK fresh instance\n'}
        expected_cells = {(name,opt) for name in fixture_files for opt in ([0] if name=='changed-source' else [0,1])}
        require(len(qualification['fixtures']) == 4, 'fixture count')
        for fixture in qualification['fixtures']:
            name = fixture['id']
            require(fixture['expectedOutput'] == expected_outputs[name], 'fixture expected output')
            require(fixture['files'] == {p:digest(b) for p,b in fixture_files[name].items()}, 'repository fixture hashes')
            require(fixture['entrypoints'] == (['main.c','lib/value.c'] if name=='multiple' else ['main.c']), 'entrypoints')
        cases = load(CHECK/'cases.json')
        require({c['id'] for c in cases} == {'hello','integers','multiple'}, 'downloaded case set')
        for case in cases:
            require(case['files'] == {p:b.decode() for p,b in fixture_files[case['id']].items()}, 'case source bytes')
            require(case['expectedOutput'] == expected_outputs[case['id']], 'case expected output')
        expected_errors = {'busy-client':'BUSY','invalid-source':'COMPILE_FAILED','missing-include':'COMPILE_FAILED',
            'unresolved-link':'COMPILE_FAILED','already-aborted':'ABORTED','active-cancellation':'ABORTED','deadline':'TIMEOUT',
            'unsupported-optimization':'UNSUPPORTED_OPTION','unsupported-target':'UNSUPPORTED_OPTION',
            'traversal-input':'INVALID_REQUEST','missing-entrypoint':'INVALID_REQUEST',
            'duplicate-entrypoint-basenames':'INVALID_REQUEST','generated-object-collision':'INVALID_REQUEST',
            'traversal-output':'INVALID_REQUEST','file-directory-collision':'INVALID_REQUEST','oversized-input':'INPUT_LIMIT',
            'too-many-files':'INPUT_LIMIT','invalid-signal':'INVALID_REQUEST','disposed-client':'DISPOSED'}
        success_controls = {'recovery-after-changed-source','byte-input-ownership','recovery-after-invalid-source',
            'recovery-after-missing-include','recovery-after-unresolved-link','recovery-after-cancellation',
            'recovery-after-timeout','recovery-after-invalid-requests','independent-client'}
        all_controls = set(expected_errors) | success_controls
        require(len(all_controls) == 28, 'independent control expectation count')
        native_bytes = {}
        artifact_records = []
        for engine,cells in [('native',qualification['nativeCells']),
                             ('node',qualification['engines']['node']['cells']),
                             ('chromium',qualification['engines']['chromium']['cells'])]:
            require(len(cells) == 7 and {(c['id'],c['optimize']) for c in cells} == expected_cells, 'required cell set')
            for cell in cells:
                key = (cell['id'],cell['optimize'])
                a = cell['artifact']
                require(safe_relative(a['path']), 'artifact path')
                path = CHECK/a['path']; data = path.read_bytes()
                require(len(data) == a['bytes'] and digest(data) == a['sha256'], 'target artifact hash')
                run = cell['run']
                require(run['status']=='passed' and run['exitCode']==run['expectedExitCode']==0 and not run['timedOut'], 'recorded runtime outcome')
                require(run['expectedOutput']==expected_outputs[key[0]] and run['stdout'].replace('\r\n','\n')==expected_outputs[key[0]]
                        and run['normalizedOutput']==expected_outputs[key[0]] and run['stderr']=='', 'recorded output oracle')
                require(run['command'][0] == qualification['runner']['path'] and run['command'][1].endswith('/check/'+a['path']), 'CI execution command identity')
                if engine=='native':
                    native_bytes[key] = data
                    require(cell['compile']['exitCode']==0 and not cell['compile']['timedOut'], 'native compilation outcome')
                    directory = path.parent
                    require(load(directory/'compile.json')==cell['compile'] and load(directory/'execution.json')==run, 'individual native receipts')
                    for name,contents in fixture_files[key[0]].items():
                        require((directory/name).read_bytes()==contents, 'downloaded native source fixture')
                else:
                    require(cell['nativeByteIdentity'] is True and data==native_bytes[key], 'hosted/native byte comparison')
                    require(cell['stages'] and all(s['exitCode']==0 for s in cell['stages']), 'hosted successful stages')
                artifact_records.append({'engine':engine,'id':key[0],'optimize':key[1],**a,
                    'recordedRuntimeVerified':True,'nativeByteIdentity':True,'expectedOutput':expected_outputs[key[0]]})
        receipt['targetArtifacts'] = artifact_records
        receipt['hostControls'] = {}
        for engine in ('node','chromium'):
            e = qualification['engines'][engine]
            controls = e['controls']
            require(len(controls)==28 and {c['name'] for c in controls}==all_controls, 'required host control set')
            for control in controls:
                name=control['name']
                require(control['status']=='passed', 'host control status')
                if name in expected_errors:
                    error=control['error']
                    require(error['code']==expected_errors[name] and not error.get('artifact'), 'control error code/artifact')
                    if name in ('already-aborted','active-cancellation'):
                        require(error['name']=='AbortError', 'abort error name')
                    if name=='deadline':require(error['name']=='TimeoutError','deadline name')
                    if name in ('invalid-source','missing-include','unresolved-link'):
                        require(error['stages'] and any(s['exitCode']!=0 for s in error['stages']), 'missing failing stage')
                        require(len(error['diagnostics'])>2,'missing compiler diagnostic')
                        needle={'missing-include':'does-not-exist.h','unresolved-link':'missing_symbol'}.get(name,'')
                        require(needle in error['diagnostics'], 'wrong compiler diagnostic')
                else:
                    require(control['stages'] and all(s['exitCode']==0 for s in control['stages']), 'recovery stages')
            receipt['hostControls'][engine] = {'count':len(controls),'names':[c['name'] for c in controls],
                'allRecordedOutcomesVerified':True,'engine':e['engine'],
                'limitation':'This independently checks the downloaded detailed records; it does not rerun the JavaScript host controls.'}
        node_raw = load(CHECK/'node-raw.json')
        require(node_raw['controls']==qualification['engines']['node']['controls'], 'Node raw controls')
        for cell in node_raw['cells']:
            require(base64.b64decode(cell['artifactBase64'],validate=True)==native_bytes[(cell['id'],cell['optimize'])], 'Node raw artifact')
        node_process = load(CHECK/'node-process.json')
        require(node_process['exitCode']==0 and not node_process['timedOut'], 'Node process result')
        require(load(CHECK/'negative-controls.json')==qualification['oracleControls'], 'negative control records')
        controls=qualification['oracleControls']
        require(len(controls)==2 and {c['name'] for c in controls}=={'incorrect-expected-output','modified-artifact'} and
                all(c['status']=='rejected-as-required' for c in controls), 'negative control coverage/outcome')
        modified=next(c for c in controls if c['name']=='modified-artifact')
        data=(CHECK/'negative-artifact-control/hello-O0.com').read_bytes()
        require(modified['referenceSha256']==digest(native_bytes[('hello',0)]) and modified['modifiedSha256']==digest(data)
                and data!=native_bytes[('hello',0)], 'negative mutated artifact identity')
        incorrect=next(c for c in controls if c['name']=='incorrect-expected-output')
        incorrect_detail=json.loads(incorrect['failure'].split(': ',1)[1])
        require(incorrect_detail['status']=='failed' and incorrect_detail['expectedOutput']!=expected_outputs['hello']
                and incorrect_detail['normalizedOutput']==expected_outputs['hello'], 'negative wrong expectation')
        receipt['negativeControls']={'count':2,'allRecordedOutcomesVerified':True,
                                    'modifiedArtifact':file_identity(CHECK/'negative-artifact-control/hello-O0.com')}
        browser=qualification['engines']['chromium']
        require(browser['workers']['count']==len(browser['workers']['urls'])==21 and
                set(browser['workers']['urls'])=={'/package/worker.mjs'}, 'browser worker records')
        require(browser['mainThreadTimerTicks']>0 and browser['network']['externalRequests']==[], 'browser responsiveness/network')
        require(browser['network']['offlineModeTested'] is False, 'offline boundary')
        require(load(CHECK/'browser-console.json')==browser['console']==[], 'browser console record')
        require(all(r['method']=='GET' and r['url'].startswith('/') for r in browser['network']['requests']), 'static asset requests')
        receipt['browser']={'engine':browser['engine'],'workers':browser['workers']['count'],
            'mainThreadTimerTicks':browser['mainThreadTimerTicks'],'localRequests':len(browser['network']['requests']),
            'externalRequests':0,'consoleEntries':0,'offlineModeTested':False}
        previous_receipt_path = OUT / 'artifact-verification-603b3f41.json'
        previous_receipt = load(previous_receipt_path)
        require(digest(previous_receipt_path.read_bytes()) ==
                'f8ad47fb0ab5ae164137b3ffecf960f57749c407a0cc49d06e48fe74286fb772',
                'previous independently verified receipt identity')
        require(previous_receipt['status'] == 'passed' and
                previous_receipt['source']['revision'] == '603b3f410639a3bb4ccc59b13aa9ffb84776f6a6',
                'previous package source boundary')
        previous_package = OUT / 'wasm-ci-603b3f41/wasm/package'
        previous_files = {f['path']: f for f in previous_receipt['innerArchive']['files']}
        current_files = {f['path']: f for f in package_files}
        require(set(previous_files) == set(current_files) and len(previous_files) == 29,
                'previous/current package inventory shape')
        comparison_files = []
        manifest_comparison = None
        for name, previous_identity in sorted(previous_files.items()):
            previous_data = (previous_package / name).read_bytes()
            require(len(previous_data) == previous_identity['bytes'] and
                    digest(previous_data) == previous_identity['sha256'],
                    'previous package bytes changed: ' + name)
            current_data = (PACKAGE / name).read_bytes()
            compared = {'path': name, 'before': previous_identity,
                        'after': current_files[name], 'byteIdentical': previous_data == current_data}
            if name == 'manifest.json':
                manifest_comparison = compared
            else:
                comparison_files.append(compared)
        require(len(comparison_files) == 28, 'nonmanifest comparison coverage')
        receipt['comparisonWith603b3f41'] = {
            'previousReceipt': file_identity(previous_receipt_path),
            'previousSourceRevision': previous_receipt['source']['revision'],
            'currentSourceRevision': EXPECTED_REVISION,
            'comparedNonmanifestFiles': len(comparison_files),
            'identicalNonmanifestFiles': sum(f['byteIdentical'] for f in comparison_files),
            'allNonmanifestBytesIdentical': all(f['byteIdentical'] for f in comparison_files),
            'files': comparison_files, 'manifest': manifest_comparison,
            'scope': 'Actual byte comparison of these two downloaded CI distributions. The manifest retains each distinct source/toolchain provenance. This does not imply cross-host reproducibility or extend the earlier native matrix to the integrated source.'}
        emu=ROOT/'.obj/wasm/native/plat/cpm/emu/+emu/emu'
        local_runner=file_identity(emu)
        old_manifest=load(ROOT/'.obj/wasm/package/manifest.json')
        require(old_manifest['native']['emuSha256']==local_runner['sha256'], 'local emulator provenance mismatch')
        local_dir=OUT/'local-rerun-e5bc9361';local_dir.mkdir(exist_ok=True)
        reruns=[]
        for artifact in artifact_records:
            path=CHECK/artifact['path'];started=time.monotonic()
            result=subprocess.run([str(emu),str(path)],cwd=local_dir,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=5)
            text=result.stdout.decode('utf-8');err=result.stderr.decode('utf-8')
            normalized=text.replace('\r\n','\n')
            require(result.returncode==0 and err=='' and normalized==expected_outputs[artifact['id']], 'independent downloaded-artifact execution')
            reruns.append({'engine':artifact['engine'],'id':artifact['id'],'optimize':artifact['optimize'],
                'artifactSha256':artifact['sha256'],'command':[str(emu),str(path)],'timeoutSeconds':5,
                'exitCode':result.returncode,'stdout':text,'stderr':err,'normalizedOutput':normalized,
                'expectedOutput':expected_outputs[artifact['id']],'durationMs':round((time.monotonic()-started)*1000,3),
                'status':'passed'})
        require(file_identity(emu)==local_runner,'local runner changed')
        receipt['independentLocalExecution']={'runner':local_runner,'runnerBuildSource':old_manifest['source'],
            'ciRunner':qualification['runner'],'sameRunnerBytesAsCI':local_runner['sha256']==qualification['runner']['sha256'],
            'host':platform.platform(),'executionCount':len(reruns),'results':reruns,
            'scope':'Runs the 21 downloaded program artifacts with the retained local emulator; no recompilation and no assertion that the local runner is the CI runner.'}
        final_source=source_metadata(ROOT,excluded_paths=tuple(manifest['sourceExcludedPaths']))
        require(final_source==source, 'source changed during verification')
        for item in receipt['inputs']:
            require(file_identity(ROOT/item['path'])==item,'downloaded evidence changed during verification')
        if options.copy_package:
            destination = options.copy_package.resolve()
            require(not destination.is_relative_to(ROOT), 'delivery copy must be outside the source checkout')
            require(not destination.is_symlink(), 'delivery copy destination is a symlink')
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((BUNDLE/'ack-wasm-cpm.zip').read_bytes())
            receipt['deliveryCopy'] = file_identity(destination)
            require(receipt['deliveryCopy']['sha256'] == receipt['innerArchive']['archive']['sha256'], 'delivery copy identity')
        receipt['status']='passed'
        receipt['summary']={'sourceRevision':EXPECTED_REVISION,'sourceTreeSha256':EXPECTED_SOURCE_HASH,
            'sourceFileCount':len(source['files']),'sourceDirty':False,'innerZip':receipt['innerArchive']['archive'],
            'packageFiles':29,'packageBytes':sum(f['bytes'] for f in package_files),
            'manifestSha256':build['manifestSha256'],'packageInventorySha256':qualification['package']['sha256'],
            'virtualFiles':38,'nativeCells':7,'nodeCells':7,'chromiumCells':7,
            'artifactHashesVerified':21,'hostedArtifactsIdenticalToNative':14,'recordedTargetExecutionsVerified':21,
            'hostControlsVerified':56,'negativeOracleControlsVerified':2,'localTargetExecutionsPassed':21,
            'node':qualification['engines']['node']['engine'],'browser':receipt['browser'],
            'comparisonWith603b3f41': {k:receipt['comparisonWith603b3f41'][k] for k in
                ('previousSourceRevision', 'currentSourceRevision', 'comparedNonmanifestFiles',
                 'identicalNonmanifestFiles', 'allNonmanifestBytesIdentical')}}
    except Exception as error:
        receipt['status']='failed';receipt['error']=str(error)
        raise
    finally:
        (OUT/'artifact-verification-e5bc9361.json').write_text(json.dumps(receipt,indent=2)+'\n')
    summary={'schemaVersion':1,'status':receipt['status'],**receipt['summary'],
        'verificationReceipt':file_identity(OUT/'artifact-verification-e5bc9361.json'),
        'deliveryCopy':receipt.get('deliveryCopy'),
        'localRunner':receipt['independentLocalExecution']['runner'],
        'ciRunner':qualification['runner'],
        'sameRunnerBytesAsCI':receipt['independentLocalExecution']['sameRunnerBytesAsCI'],
        'limitations':['No JavaScript host suite rerun; detailed downloaded outcomes verified',
                       'Downloaded CI native tool/runner binaries not included; their claimed inventory is checked internally',
                       'Independent local execution uses its separately identified retained emulator',
                       'No cross-host binary reproducibility or additional language/browser/offline qualification']}
    (OUT/'remote-summary-e5bc9361.json').write_text(json.dumps(summary,indent=2)+'\n')
    (OUT/'package-comparison-603b3f41-e5bc9361.json').write_text(json.dumps(receipt['comparisonWith603b3f41'],indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
