#!/usr/bin/env python3
"""Exercise the supplemental checker against one real and two altered artifacts.

Synthetic artifacts remain local checker inputs. Their repaired hashes and
placeholder run/artifact IDs are not independently fetched GitHub identities.
No compiler, emulator or browser is invoked by these retained-byte controls.
"""
import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
AUDIT = HERE.parents[2]
REVISION = 'd2da1324bdf929dd35e86f4195ad20beeaf6c145'
BASE = {'id': 15646048082, 'bytes': 195933754,
        'sha256': '0cb7e708f8ca7561f87cde04750048ca71b638b5fc95bcf10d3e6051e1c8098f'}
PREFIX = 'wasm-mips-only/.obj/wasm'


def require(value, message):
    if not value:
        raise ValueError(message)


def record(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def encoded(value):
    return (json.dumps(value, indent=2) + '\n').encode()


def run(command, log):
    with log.open('wb') as stream:
        result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, timeout=240)
    return result.returncode


def mutated_artifact(original, target, case):
    with zipfile.ZipFile(original) as outer:
        with zipfile.ZipFile(io.BytesIO(outer.read(PREFIX + '/ack-wasm.zip'))) as inner:
            contents = {entry.filename: inner.read(entry) for entry in inner.infolist()}
            manifest = json.loads(contents['manifest.json'])
            if case == 'mips-module-mismatch':
                path = 'stage-cem.wasm'
                before = contents[path]
                contents[path] = before[:-1] + bytes([before[-1] ^ 1])
                for entry in manifest['files']:
                    if entry['path'] == path:
                        entry.update(record(contents[path]))
                mutation = {'path': PREFIX + '/package/' + path, 'before': record(before),
                            'after': record(contents[path]), 'change': 'Toggle the final byte of only the isolated MIPS compiler module.'}
            else:
                duplicate = copy.deepcopy(manifest['filesystemInventory'][0])
                manifest['filesystemInventory'].append(duplicate)
                mutation = {'path': duplicate['path'], 'change': 'Append one exact duplicate filesystemInventory row to only the MIPS manifest.'}
            contents['manifest.json'] = encoded(manifest)
            rebuilt = io.BytesIO()
            with zipfile.ZipFile(rebuilt, 'w') as destination:
                for entry in inner.infolist():
                    destination.writestr(copy.copy(entry), contents[entry.filename])
        receipt = json.loads(outer.read(PREFIX + '/build-receipt.json'))
        receipt['archive'] = record(rebuilt.getvalue())
        receipt['manifestSha256'] = record(contents['manifest.json'])['sha256']
        replacements = {PREFIX + '/ack-wasm.zip': rebuilt.getvalue(),
                        PREFIX + '/package/manifest.json': contents['manifest.json'],
                        PREFIX + '/build-receipt.json': encoded(receipt)}
        if case == 'mips-module-mismatch':
            replacements[PREFIX + '/package/stage-cem.wasm'] = contents['stage-cem.wasm']
        with zipfile.ZipFile(target, 'w') as destination:
            for entry in outer.infolist():
                destination.writestr(copy.copy(entry), replacements.get(entry.filename, outer.read(entry)))
    return mutation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--artifact', required=True, type=Path)
    parser.add_argument('--summary', required=True, type=Path)
    parser.add_argument('--scratch', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.scratch.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    helper = HERE / 'verify-supplemental-membership.py'
    old_helper = AUDIT / 'verify_artifact.py'
    require(record(args.artifact.read_bytes()) == {key: BASE[key] for key in ('bytes', 'sha256')}, 'real predecessor artifact identity')
    base_summary = json.loads(args.summary.read_bytes())
    require(base_summary['source'] == REVISION and base_summary['status'] == 'passed'
            and base_summary['artifact'] == BASE and base_summary['workflowRun'] == 46946428844, 'real predecessor full audit identity')
    report = {'schemaVersion': 1, 'status': 'failed', 'purpose': 'Checker controls only; no current-source qualification.',
              'baseArtifact': BASE, 'baseSource': REVISION, 'baseWorkflowRun': 46946428844,
              'helpers': {str(path.relative_to(args.repo)): record(path.read_bytes())
                          for path in (helper, old_helper, Path(__file__).resolve())},
              'controls': [], 'limits': ['Two intentionally modified artifacts use locally repaired digests and placeholder run/artifact IDs 1, not API identities.',
                                       'No new compiler, emulator or browser executions; no 4c9ee7a2 qualification.']}
    for case in ('real-valid-predecessor', 'mips-module-mismatch', 'duplicate-payload-inventory'):
        print('Checking ' + case, flush=True)
        synthetic = case != 'real-valid-predecessor'
        artifact, summary = args.artifact, args.summary
        detail = {'name': case, 'synthetic': synthetic, 'expectedExitCode': 1 if synthetic else 0}
        if synthetic:
            artifact = args.scratch / (case + '.zip')
            detail['mutation'] = mutated_artifact(args.artifact, artifact, case)
            identity = record(artifact.read_bytes())
            old_output = args.scratch / (case + '-old-audit')
            old_command = [sys.executable, '-B', str(old_helper), '--repo', str(args.repo), '--artifact', str(artifact),
                           '--output', str(old_output), '--revision', REVISION, '--artifact-sha256', identity['sha256'],
                           '--artifact-bytes', str(identity['bytes']), '--artifact-id', '1', '--workflow-run', '1']
            old_exit = run(old_command, args.scratch / (case + '-old-verifier.log'))
            require(old_exit == 0, 'old full verifier should reach its success/report-only path for ' + case)
            summary = old_output / 'summary.json'
            old_result = json.loads(summary.read_bytes())
            require(old_result['status'] == 'passed', 'expected old verifier pass')
            differences = old_result['independentFullAndMipsBuilds']
            if case == 'mips-module-mismatch':
                require(differences['differentWasmModules'] == ['stage-cem.wasm'], 'old helper must report the actual module mismatch')
            retained_old = args.output / (case + '-old-verifier-summary.json')
            retained_old.write_bytes(summary.read_bytes())
            detail['oldVerifier'] = {'exitCode': old_exit, 'status': old_result['status'],
                                     'comparison': differences, 'summary': retained_old.name, **record(summary.read_bytes())}
        else:
            identity = {key: BASE[key] for key in ('bytes', 'sha256')}
        result_path = args.output / (case + '.json')
        command = [sys.executable, '-B', str(helper), '--artifact', str(artifact), '--artifact-sha256', identity['sha256'],
                   '--artifact-bytes', str(identity['bytes']), '--revision', REVISION, '--summary', str(summary), '--output', str(result_path)]
        exit_code = run(command, args.scratch / (case + '-supplement.log'))
        result = json.loads(result_path.read_bytes())
        require(exit_code == detail['expectedExitCode'], 'unexpected supplemental checker status for ' + case)
        if case == 'mips-module-mismatch':
            require(result['errors'] == ['full/MIPS byte equality: wasm'], 'module mismatch must reach the intended rejection')
        if case == 'duplicate-payload-inventory':
            require(result['errors'] == ['mips filesystem inventory: duplicate inventory path'], 'duplicate must reach the intended rejection')
        detail.update(passed=True, artifact=identity, actualExitCode=exit_code, checkerStatus=result['status'],
                      rejection=result['errors'], report=result_path.name, reportIdentity=record(result_path.read_bytes()))
        report['controls'].append(detail)
    report['status'] = 'passed'
    (args.output / 'checker-controls.json').write_bytes(encoded(report))
    print(json.dumps({'status': 'passed', 'controls': len(report['controls']), 'report': str(args.output / 'checker-controls.json')}, indent=2))


if __name__ == '__main__':
    main()
