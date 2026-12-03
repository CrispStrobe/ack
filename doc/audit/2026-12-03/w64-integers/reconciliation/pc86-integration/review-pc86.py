#!/usr/bin/env python3
"""Verify packaged PC86 declarations and retained external-EM receipts, not replay."""
import argparse, ast, hashlib, json, re, shlex, subprocess, sys, zipfile
from pathlib import Path

ENCODER = '/ack/lib/ack/em_encode'
EM22 = {'word': 2, 'pointer': 2, 'targets': ['em22', 'cpm', 'pc86']}
EM44 = {'word': 4, 'pointer': 4, 'targets': ['em44', 'linux386']}
FIXED = {'capability-declared', 'optional-models-and-targets', 'fresh-state-repeat',
         'compact-em44', 'missing-runtime-refused', 'ack-diagnostic-surfaces',
         'timeout-then-recovery', 'instruction-limit-then-recovery',
         'instruction-limit-boundary', 'cancellation', 'output-limit', 'busy-and-disposed'}
CONTROLS = FIXED | {f'readable-{target}-O{o}' for target in ('em44', 'linux386') for o in (0, 1)}
CONTROLS |= {f'readable-em22-{target}-O{o}' for target in EM22['targets'] for o in (0, 1)}
CONTROLS |= {f'compact-em22-{target}' for target in EM22['targets']}
def require(value, message):
    if not value: raise ValueError(message)
def sha(data): return hashlib.sha256(data).hexdigest()
def fingerprint(stream):
    digest, size = hashlib.sha256(), 0
    while chunk := stream.read(1024 * 1024): digest.update(chunk); size += len(chunk)
    return {'bytes': size, 'sha256': digest.hexdigest()}

def audit(args):
    require(re.fullmatch(r'[0-9a-f]{40}', args.revision), 'an exact 40-character revision is required')
    def source(path): return subprocess.check_output(['git', '-C', str(args.repo), 'show', args.revision + ':' + path])
    with zipfile.ZipFile(args.zip) as z:
        names = [entry.filename for entry in z.infolist() if not entry.is_dir()]
        require(len(names) == len(set(names)), 'duplicate ZIP members')
        anchors = [n for n in ('wasm/package/manifest.json', '.obj/wasm/package/manifest.json') if n in names]
        require(len(anchors) == 1, 'main hosted package missing or ambiguous')
        prefix = anchors[0][:-len('wasm/package/manifest.json')]
        def raw(path): return z.read(prefix + 'wasm/' + path)
        manifest_bytes = raw('package/manifest.json'); manifest = json.loads(manifest_bytes)
        build = json.loads(raw('build-receipt.json')); provenance = manifest['source']
        require(manifest['schemaVersion'] == build['schemaVersion'] == 1, 'unsupported schema')
        require(provenance['revision'] == args.revision and provenance['dirty'] is False and provenance['changedPaths'] == [], 'wrong or dirty package source')
        require(provenance['repository'] == 'https://github.com/CrispStrobe/ack', 'wrong source repository')
        require(build['source'] == provenance and build['manifestSha256'] == sha(manifest_bytes), 'build/manifest source binding')
        caps = manifest['capabilities']; external = caps['externalEm']
        require(external == {'models': {'em22': EM22, 'em44': EM44}, 'runtimes': ['c'], 'targets': EM22['targets'] + EM44['targets']}, 'external EM declaration lacks the exact five qualified routes')
        require(caps['dataModelSchemaVersion'] == 1, 'missing SC01 data models')
        inventory = {row['path']: row for row in manifest['files']}
        require(len(inventory) == len(manifest['files']), 'duplicate package inventory entries')
        def asset(name):
            data, entry = raw('package/' + name), inventory[name]
            require(entry['bytes'] == len(data) and entry['sha256'] == sha(data), 'asset inventory differs: ' + name)
            return data
        api = asset('ack.mjs')
        require(api == source('wasm/ack.mjs'), 'public ack.mjs differs from pinned Git')
        require(asset('runtime.mjs') == source('wasm/runtime.mjs'), 'runtime.mjs differs from pinned Git')
        public = re.search(r'em22:\s*Object\.freeze\(\{word:\s*(\d+),\s*pointer:\s*(\d+),\s*targets:\s*Object\.freeze\((\[[^\]]+\])\)\}\)', api.decode())
        require(public and {'word': int(public[1]), 'pointer': int(public[2]), 'targets': ast.literal_eval(public[3])} == EM22, 'public API EM22 declaration differs')
        filesystem_inventory = {row['path']: row for row in manifest['filesystemInventory']}
        require(len(filesystem_inventory) == len(manifest['filesystemInventory']), 'duplicate filesystem inventory entries')
        widths = {}
        for target in EM22['targets']:
            detail = caps['targetDetails'][target]; model = detail['dataModel']
            path = 'plat/' + target + '/descr'; descriptor = source(path)
            declarations = {key: re.findall(r'^var\s+' + key + r'\s*=\s*(\d+)\s*$', descriptor.decode(), re.M) for key in ('w', 'p')}
            require(declarations == {'w': ['2'], 'p': ['2']}, 'pinned source widths differ: ' + target)
            require(model['schemaVersion'] == 1 and model['profile'] == 'ack-' + target + '-default' and model['em'] == {'wordBytes': 2, 'pointerBytes': 2}, 'declared widths differ: ' + target)
            require(model['c']['int']['bytes'] == model['c']['pointer']['bytes'] == 2, 'C/EM widths differ: ' + target)
            require(model['descriptor'] == {'path': path, 'sha256': sha(descriptor)}, 'descriptor source identity differs: ' + target)
            entry = filesystem_inventory['/ack/share/ack/descr/' + target]
            require(entry['sha256'] == entry['nativeSha256'] == sha(descriptor) and entry['bytes'] == len(descriptor), 'descriptor inventory differs: ' + target)
            require(ENCODER in detail['stages'] and ENCODER in manifest['stages'], 'missing target encoder: ' + target)
            widths[target] = {'wordBytes': 2, 'pointerBytes': 2, 'descriptorSha256': sha(descriptor)}
        encoder = manifest['stages'][ENCODER]
        require(set(encoder) == {'module', 'wasm'}, 'unexpected encoder declaration')
        for name in encoder.values(): asset(name)
        workflow = source('.github/workflows/wasm.yml')
        step = re.search(r'^      - name: Compile external EM in Wasm and run it in the public EM runner\n(.*?)(?=^      - name:|\Z)', workflow.decode(), re.M | re.S)
        require(step, 'pinned workflow external-EM step missing')
        run = re.search(r'^        run: >-\n(.*)', step[1], re.M | re.S)
        require(run, 'unrecognized external-EM workflow command')
        command = shlex.split(' '.join(line.strip() for line in run[1].splitlines()))
        require(command[:2] == ['node', 'tests/wasm/external-em.mjs'], 'wrong workflow harness')
        for option, expected in {'--package': '.obj/wasm/extracted', '--native-ackdir': '.obj/wasm/native/staging',
                                 '--pc86-emu': '.obj/wasm/native/plat/pc86/emu/+emu/emu', '--output': '.obj/wasm/external-em'}.items():
            require(command.count(option) == 1 and command[command.index(option) + 1] == expected, 'missing or wrong workflow option: ' + option)
        report_bytes = raw('external-em/external-em.json'); report = json.loads(report_bytes)
        require(report['schemaVersion'] == 1 and report['status'] == 'passed' and report['nativeOracle'] is True and report['linux386Runner'] is True, 'external-EM gate status/oracles')
        require(report['fixtureSha256'] == sha(source('tests/external-em/program.e')), 'external-EM fixture identity')
        rows = {row['name']: row for row in report['results']}
        require(len(rows) == len(report['results']) == len(CONTROLS) == 25 and set(rows) == CONTROLS, 'external-EM control membership differs')
        require(all(row['status'] == 'passed' for row in rows.values()), 'failed external-EM control')
        require(rows['capability-declared']['targets'] == external['targets'], 'observed capability differs')
        expected = source('tests/external-em/program22.stdout')
        require(b'\r' not in expected, 'expected fixture is no longer LF-only')
        expected = expected.replace(b'\n', b'\n\r'); expected_sha = sha(expected)
        pc86 = {}
        for name in ('readable-em22-pc86-O0', 'readable-em22-pc86-O1', 'compact-em22-pc86'):
            row = rows[name]
            require(row.get('stdoutSha256') == expected_sha, 'missing or wrong observed LF-CR output: ' + name)
            require(re.fullmatch(r'[0-9a-f]{64}', row.get('artifactSha256', '')), 'missing artifact identity: ' + name)
            if name.startswith('readable-'): require(row.get('nativeBytes') == 'equal', 'missing native byte comparison: ' + name)
            pc86[name] = row
        retained = {'member': prefix + 'wasm/external-em/external-em.json', 'sha256': sha(report_bytes)}
    with args.zip.open('rb') as stream: zip_identity = fingerprint(stream)
    return {'schemaVersion': 1, 'status': 'passed', 'source': provenance, 'artifact': zip_identity,
            'manifestSha256': sha(manifest_bytes), 'publicApiSha256': sha(api), 'sourceWidths': widths,
            'workflowSha256': sha(workflow), 'workflowCommand': command, 'retainedReport': retained,
            'controls': 25, 'pc86': pc86, 'expectedLFCR': {'bytes': len(expected), 'sha256': expected_sha},
            'scope': 'Package declarations and retained external-EM receipt verification; no image or stdout replay.',
            'limits': ['The external-EM receipt retains digests, not its raw PC86 images or stdout bytes.',
                       'Recorded nativeBytes equality is checked as a receipt claim, not independently replayed.',
                       'The complete sourceTreeSha256 is retained without independent full-tree recomputation.',
                       'Other PC86 matrix observations have a separate audit and are not substituted for this fixture.']}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('zip', 'repo', 'output'): parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--revision', required=True); args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True); args.output.unlink(missing_ok=True)
    try: result = audit(args)
    except Exception as error: result = {'schemaVersion': 1, 'status': 'failed', 'revision': args.revision, 'error': str(error)}
    result['auditorSha256'] = sha(Path(__file__).read_bytes())
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({key: result[key] for key in ('status', 'controls', 'error') if key in result}))
    return 0 if result['status'] == 'passed' else 1
if __name__ == '__main__': sys.exit(main())
