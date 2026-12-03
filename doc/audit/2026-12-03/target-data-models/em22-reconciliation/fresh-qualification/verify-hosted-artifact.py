#!/usr/bin/env python3
"""Audit retained hosted SC01 evidence in place; never extract the large ZIP."""
import argparse, base64, hashlib, io, json, re, subprocess, sys, zipfile
from pathlib import Path

FRONTEND = '/ack/lib/ack/em_cemcom.ansi'
TYPES = {'short': ('short', 's'), 'int': ('int', 'i'), 'long': ('long', 'l'),
         'longLong': ('long long', 'q'), 'pointer': ('void *', 'p'),
         'float': ('float', 'f'), 'double': ('double', 'd'), 'longDouble': ('long double', 'x')}
def need(condition, message):
    if not condition: raise ValueError(message)
def sha(data): return hashlib.sha256(data).hexdigest()
def digest(stream):
    value, size = hashlib.sha256(), 0
    while chunk := stream.read(1024 * 1024): value.update(chunk); size += len(chunk)
    return {'bytes': size, 'sha256': value.hexdigest()}
def unique(rows, key):
    result = {row[key]: row for row in rows}
    need(len(result) == len(rows), 'duplicate ' + key)
    return result
def members(z):
    names = [entry.filename for entry in z.infolist() if not entry.is_dir()]
    need(len(names) == len(set(names)), 'duplicate ZIP members')
    need(all(not name.startswith('/') and '\\' not in name and
             all(p not in ('', '.', '..') for p in name.split('/')) for name in names), 'unsafe ZIP path')
    return set(names)
def fixture(model, negative):
    lines = ['/* Source-derived layout assertions; no target execution. */']
    for name, (spelling, _) in TYPES.items():
        layout = model['c'][name]
        if name == 'longLong' and layout is None: continue
        lines += [f'struct layout_{name} {{ char pad; {spelling} value; }};',
                  f'typedef char size_{name}[(sizeof({spelling}) == {layout["bytes"]}) ? 1 : -1];',
                  f'typedef char align_{name}[((sizeof(struct layout_{name}) - sizeof({spelling})) == {layout["alignmentBytes"]}) ? 1 : -1];']
    if negative: lines += [f'typedef char deliberate_wrong_int_size[(sizeof(int) == {model["c"]["int"]["bytes"] + 1}) ? 1 : -1];']
    return '\n'.join(lines + ['int main(void) { return 0; }', ''])

def audit(args):
    need(re.fullmatch(r'[0-9a-f]{40}', args.revision), 'revision must be an exact commit SHA')
    def git(path):
        return subprocess.check_output(['git', '-C', str(args.repository), 'show', args.revision + ':' + path])
    catalog = json.loads(git('wasm/targets.json'))['targets']
    expected_targets = sorted(catalog)
    need(len(expected_targets) == 23, 'expected the complete 23-target catalog')
    with args.artifact.open('rb') as stream: archive_identity = digest(stream)
    with zipfile.ZipFile(args.artifact) as z:
        names = members(z)
        anchors = [n for n in ('wasm/package/manifest.json', '.obj/wasm/package/manifest.json') if n in names]
        need(len(anchors) == 1, 'missing or ambiguous hosted package')
        prefix = anchors[0][:-len('wasm/package/manifest.json')]
        def raw(path):
            name = prefix + 'wasm/' + path
            need(name in names, 'missing CI-retained member: ' + name)
            return z.read(name)
        def read(path): return json.loads(raw(path))
        manifest_bytes = raw('package/manifest.json')
        m, build = json.loads(manifest_bytes), read('build-receipt.json')
        declared, live = read('data-models.json'), read('data-model-live.json')
        need(m['schemaVersion'] == build['schemaVersion'] == declared['schemaVersion'] == live['schemaVersion'] == 1, 'schema')
        source = m['source']
        need(source['revision'] == args.revision and source['dirty'] is False and source['changedPaths'] == [], 'unclean or wrong compiler source')
        need(source['repository'] == 'https://github.com/CrispStrobe/ack' and re.fullmatch(r'[0-9a-f]{64}', source['sourceTreeSha256']), 'source identity')
        need(build['source'] == source == live['package']['source'], 'source receipts disagree')
        manifest_sha = sha(manifest_bytes)
        need(build['manifestSha256'] == declared['manifestSha256'] == live['package']['manifestSha256'] == manifest_sha, 'manifest receipt binding')
        need(live['package']['path'] == '/home/runner/work/ack/ack/.obj/wasm/extracted', 'live report is not the hosted extracted-package run')
        harness = 'tests/wasm/data-model-live.mjs'
        need(live['harness'] == {'path': harness, 'sha256': sha(git(harness))}, 'live harness differs from pinned source')
        need(live['engine']['name'] == 'node' and live['engine']['platform'] == 'linux', 'unexpected live host')
        caps, files = m['capabilities'], unique(m['files'], 'path')
        need(caps['dataModelSchemaVersion'] == 1 and sorted(caps['targets']) == expected_targets and len(caps['targets']) == 23, 'incomplete capability catalog')
        need(set(caps['targetDetails']) == set(expected_targets), 'target detail membership')
        package_prefix = prefix + 'wasm/package/'
        need({n[len(package_prefix):] for n in names if n.startswith(package_prefix)} == set(files) | {'manifest.json'}, 'outer package membership')
        observed_files = {}
        for path, entry in files.items():
            need('/' not in path and path not in ('', '.', '..'), 'non-flat package asset')
            with z.open(package_prefix + path) as stream: actual = digest(stream)
            need(actual == {'bytes': entry['bytes'], 'sha256': entry['sha256']}, 'package asset differs: ' + path)
            observed_files[path] = actual
        nested_bytes = raw('ack-wasm.zip')
        need(raw('ack-wasm-cpm.zip') == nested_bytes, 'the compatibility archive used by the live gate differs from the release archive')
        need(build['archive']['path'].endswith('/.obj/wasm/ack-wasm.zip') and
             build['archive']['bytes'] == len(nested_bytes) and build['archive']['sha256'] == sha(nested_bytes), 'nested archive receipt')
        with zipfile.ZipFile(io.BytesIO(nested_bytes)) as nested:
            need(members(nested) == set(files) | {'manifest.json'}, 'nested package membership')
            need(nested.read('manifest.json') == manifest_bytes, 'nested manifest differs')
            for path, expected in observed_files.items():
                with nested.open(path) as stream: need(digest(stream) == expected, 'nested asset differs: ' + path)
        fs_bytes = raw('package/' + m['filesystem'])
        fs = json.loads(fs_bytes)
        need(m['filesystem'] == 'filesystem.json' and fs['schemaVersion'] == 1 and declared['filesystemSha256'] == sha(fs_bytes), 'filesystem binding')
        payloads, inventory = unique(fs['files'], 'path'), unique(m['filesystemInventory'], 'path')
        need(set(payloads) == set(inventory) and len(payloads) == m['filesystemFileCount'], 'filesystem membership')
        for path, entry in payloads.items():
            need(path.startswith('/ack/') and '\\' not in path and all(p not in ('', '.', '..') for p in path.split('/')[1:]), 'filesystem path')
            data = base64.b64decode(entry['data'], validate=True)
            need(len(data) == inventory[path]['bytes'] and sha(data) == inventory[path]['sha256'], 'filesystem payload differs: ' + path)
        descriptors = {}
        for target in expected_targets:
            model = caps['targetDetails'][target]['dataModel']
            need(model['profile'] == 'ack-' + target + '-default' and model['schemaVersion'] == 1, 'data-model identity')
            for field, path in [('descriptor', 'plat/' + target + '/descr'), ('frontend', 'lib/descr/fe')]:
                virtual = '/ack/share/ack/descr/' + (target if field == 'descriptor' else 'fe')
                data = base64.b64decode(payloads[virtual]['data'], validate=True)
                need(model[field] == {'path': path, 'sha256': sha(data)} and data == git(path), 'descriptor differs from pinned Git: ' + path)
                need(inventory[virtual]['nativeSha256'] == sha(data), 'native descriptor digest: ' + path)
                descriptors[virtual] = {'sourcePath': path, 'bytes': len(data), 'sha256': sha(data)}
        need(declared['status'] == 'passed' and sorted(declared['targets']) == expected_targets and declared['descriptors'] == descriptors, 'decoded descriptor report')
        need(live['status'] == 'passed' and live['optimization'] == [0, 1] and live['timeoutMs'] == 60000, 'live gate status/limits')
        need(live['targets'] == live['advertisedTargets'] == caps['targets'], 'live target membership')
        need(all(type(c['optimize']) is int for c in live['cells']), 'noninteger optimization level')
        cells = {(c['target'], c['optimize']): c for c in live['cells']}
        need(len(cells) == len(live['cells']) == 46 and set(cells) == {(t, o) for t in expected_targets for o in (0, 1)}, 'live target/optimization grid')
        artifacts = []
        for (target, optimize), cell in cells.items():
            detail, model = caps['targetDetails'][target], cell['declaredModel']
            need(cell['status'] == 'passed' and model == detail['dataModel'], 'cell declaration mismatch')
            for negative, key in [(False, 'positive'), (True, 'negative')]:
                row = cell[key]
                need(row['status'] == 'passed' and 'failure' not in row, 'failed raw observation')
                need(row['request'] == {'language': 'c', 'target': target, 'optimize': optimize, 'entrypoints': ['layout.c']}, 'wrong raw request')
                text = fixture(model, negative)
                need(row['source'] == {'filename': 'layout.c', 'text': text, 'bytes': len(text.encode()), 'sha256': sha(text.encode())}, 'raw source or digest differs')
                value = row['error' if negative else 'result']
                need(('result' if negative else 'error') not in row and value['target'] == target and value['language'] == 'c', 'wrong compiler result')
                stages = value['stages']
                need(stages and all(s['program'] in detail['stages'] and 'error' not in s and type(s['exitCode']) is int for s in stages), 'invalid stage observations')
                frontends = [s for s in stages if s['program'] == FRONTEND]
                need(len(frontends) == 1, 'missing or duplicate real frontend invocation')
                front = frontends[0]
                flags = {k: (int(size), int(align)) for arg in front['args'] if arg.startswith('-V')
                         for k, size, align in re.findall(r'([wispldfxq])(\d+)\.(\d+)', arg[2:])}
                for name, (_, flag) in TYPES.items():
                    layout = model['c'][name]
                    need((flag not in flags) if layout is None else flags.get(flag) == (layout['bytes'], layout['alignmentBytes']), 'frontend layout flags differ')
                need(flags['w'][0] == model['em']['wordBytes'] and flags['p'][0] == model['em']['pointerBytes'], 'frontend EM widths differ')
                if negative:
                    need(value['code'] == 'COMPILE_FAILED' and 'artifact' not in value and type(value['exitCode']) is int and value['exitCode'] > 0, 'not a compiler refusal')
                    need(0 < front['exitCode'] < 128 and stages[-1] is front and all(s is front or s['exitCode'] == 0 for s in stages), 'refusal outside frontend')
                    need('array size is negative' in value.get('diagnostics', ''), 'wrong refusal diagnostic')
                else:
                    need(value['exitCode'] == 0 and all(s['exitCode'] == 0 for s in stages) and any(s['program'] in ('/ack/lib/ack/em_led', '/ack/lib/ack/em_ass') for s in stages), 'positive did not link')
                    need(value['filename'] == 'program' + detail['extension'], 'wrong linked output name')
                    image = value['artifact']; data = base64.b64decode(image['base64'], validate=True)
                    need(0 < len(data) <= detail['maxArtifactBytes'] and image['bytes'] == len(data) and image['sha256'] == sha(data), 'linked artifact bytes/digest')
                    artifacts.append({'target': target, 'optimize': optimize, 'bytes': len(data), 'sha256': sha(data)})
        expected_summary = {'cells': 46, 'expectedCells': 46, 'linked': 46, 'checkedFrontendRefusals': 46, 'failed': 0}
        need(live['summary'] == expected_summary, 'live summary disagrees with audited cells')
        return {'schemaVersion': 1, 'status': 'passed', 'source': source, 'artifact': archive_identity,
                'manifestSha256': manifest_sha, 'nestedArchive': {'bytes': len(nested_bytes), 'sha256': sha(nested_bytes), 'liveCompatibilityArchiveMatches': True},
                'retainedReports': {p: {'member': prefix + 'wasm/' + p, 'sha256': sha(raw(p))} for p in ('data-models.json', 'data-model-live.json', 'build-receipt.json')},
                'packageFiles': len(files), 'filesystemPayloads': len(payloads), 'descriptors': descriptors,
                'liveSummary': expected_summary, 'linkedArtifacts': artifacts, 'host': live['engine'],
                'limits': ['Full sourceTreeSha256 retained, not independently recomputed.',
                           'Retained frontend/link observations audited; this checker does not rerun compiler or target programs.']}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('artifact', 'repository', 'output'): parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args(); args.output.parent.mkdir(parents=True, exist_ok=True); args.output.unlink(missing_ok=True)
    try: result = audit(args)
    except Exception as error: result = {'schemaVersion': 1, 'status': 'failed', 'error': str(error), 'revision': args.revision}
    result['auditorSha256'] = sha(Path(__file__).read_bytes())
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({k: result[k] for k in ('status', 'error', 'packageFiles', 'filesystemPayloads', 'liveSummary') if k in result}))
    return 0 if result['status'] == 'passed' else 1
if __name__ == '__main__': sys.exit(main())
