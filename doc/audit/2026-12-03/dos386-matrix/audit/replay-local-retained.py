#!/usr/bin/env python3
"""Verify and replay the retained local DOS qualification without live runners.

Every archive member is checked against the committed inventory before a fresh
extraction is audited. Original absolute paths in receipts are never opened.
The original and retry Occam failures remain failed qualification attempts.
"""
import argparse
import ast
import gzip
import importlib.util
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tarfile

SOURCE = '51c3e61b190763f50ec0fa6d0576d6bb7a2954ef'
BASELINE_SOURCE = '7da0314f44e7902cfb914c183a2befd2158b3475'
BASELINE_INVENTORY = 'doc/audit/2026-12-03/dos86-matrix/remote-7da0314f/retained-files.json.gz'
SPEC = importlib.util.spec_from_file_location('independent_retained_dos_bytes', Path(__file__).with_name('verify-dos-artifact.py'))
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def load(path):
    return audit.load_json(path.read_bytes())


def extract(evidence, output, revision):
    retention = load(evidence / 'retention.json')
    parts = load(evidence / 'archive-parts.json')
    audit.require(retention['schemaVersion'] == parts['schemaVersion'] == 1
                  and retention['sourceRevision'] == revision, 'retention schema/source')
    audit.require(parts['archive'] == retention['archive'] and parts['parts'] == retention['parts'], 'consistent archive identities')
    audit.require(parts['parts'] and len(parts['parts']) == len({row['path'] for row in parts['parts']}), 'unique ordered archive parts')
    archive_path = output / 'retained-evidence.tar.xz'
    with archive_path.open('xb') as stream:
        for row in parts['parts']:
            audit.safe_path(row['path'])
            data = (evidence / row['path']).read_bytes()
            audit.verify(data, row, 'retained archive part')
            stream.write(data)
    audit.verify(archive_path.read_bytes(), retention['archive'], 'reassembled retained archive')
    record = retention['retainedInventory']
    audit.safe_path(record['path'])
    compressed = (evidence / record['path']).read_bytes()
    audit.verify(compressed, record, 'compressed retained inventory')
    decoded = gzip.decompress(compressed)
    audit.verify(decoded, {'bytes': record['decodedBytes'], 'sha256': record['decodedSha256']}, 'decoded retained inventory')
    inventory = audit.load_json(decoded)
    audit.require(inventory['schemaVersion'] == 1, 'retained inventory schema')
    files, directories = inventory['files'], inventory['directories']
    entries = directories + files
    audit.require(len(entries) < 100000 and len(entries) == len({row['path'] for row in entries}), 'unique bounded retained membership')
    for row in entries:
        audit.safe_path(row['path'])
        audit.require(type(row['mode']) is int and 0 <= row['mode'] <= 0o777, 'regular permission bits only')
    audit.require(all(row['type'] == 'file' for row in files)
                  and all(row['type'] == 'directory' for row in directories), 'inventory entry types')
    total_bytes = sum(row['bytes'] for row in files)
    audit.require(len(files) == retention['retainedFileCount']
                  and len(directories) == retention['retainedDirectoryCount']
                  and total_bytes == retention['retainedFileBytes'] < 4 * 1024 ** 3, 'retention totals')
    expected = {row['path']: row for row in entries}
    file_paths, directory_paths = {row['path'] for row in files}, {row['path'] for row in directories}
    for path in expected:
        parents = [parent.as_posix() for parent in PurePosixPath(path).parents if parent.as_posix() != '.']
        audit.require(all(parent in directory_paths for parent in parents), 'complete retained parent directory inventory')
    extracted = output / 'extracted'
    extracted.mkdir()
    with tarfile.open(archive_path, 'r:xz') as archive:
        members = archive.getmembers()
        audit.require(len(members) == len(expected) and len({row.name for row in members}) == len(members)
                      and {row.name for row in members} == set(expected), 'exact archive member inventory')
        audit.require([row.name for row in members] == sorted(directory_paths) + sorted(file_paths), 'documented archive ordering')
        for member in members:
            record = expected[member.name]
            audit.require(member.uid == member.gid == member.mtime == 0 and member.mode == record['mode'], 'retained archive mode/metadata')
            path = extracted / member.name
            if record['type'] == 'directory':
                audit.require(member.isdir() and member.size == 0, 'regular retained directory')
                path.mkdir(exist_ok=True)
            else:
                audit.require(member.isfile() and member.size == record['bytes'] <= 96 * 1024 * 1024, 'bounded regular retained file')
                with archive.extractfile(member) as stream:
                    data = stream.read()
                audit.verify(data, record, 'actual retained member: ' + member.name)
                path.write_bytes(data)
            path.chmod(record['mode'])
    for row in entries:
        path = extracted / row['path']
        audit.require(not path.is_symlink() and stat.S_IMODE(path.stat().st_mode) == row['mode'], 'extracted permissions')
        if row['type'] == 'file':
            audit.verify(path.read_bytes(), row, 'extracted retained bytes')
    return extracted, {'archive': retention['archive'], 'parts': len(parts['parts']),
                       'files': len(files), 'directories': len(directories), 'fileBytes': total_bytes,
                       'inventoryCompressed': audit.identity(compressed), 'inventoryDecoded': audit.identity(decoded),
                       'exactMembership': True, 'allBytesAndModesVerified': True}


def focused_replay(extracted, repo, revision):
    original_root = extracted / 'qualification/occam-dos-original'
    retry_root = extracted / 'qualification/occam-dos-retry'
    original, retry = load(original_root / 'qualification.json'), load(retry_root / 'qualification.json')
    audit.require(original['sourceRevision'] == retry['sourceRevision'] == revision, 'both Occam attempts source')
    audit.require(original['status'] == retry['status'] == 'failed', 'preserved failed Occam attempt status')
    audit.require([sum(row['passed'] for row in report['cells']) for report in (original, retry)] == [63, 62], 'separate observed Occam totals')
    for field in ('sourceSha256', 'inputStagingSha256', 'dependencies', 'configuration'):
        audit.require(original[field] == retry[field], 'unchanged full-retry inputs: ' + field)
    def cell(report, name, opt):
        rows = [row for row in report['cells'] if (row['target'], row['case'], row['optimization']) == ('msdos386', name, opt)]
        audit.require(len(rows) == 1, 'one selected Occam case')
        return rows[0]
    failed, same_o0 = cell(original, 'deadlock', 1), cell(original, 'deadlock', 0)
    audit.require(not failed['passed'] and failed['runner']['timedOut'] is True
                  and failed['runner']['exitCode'] is None and failed['dosResultHex'] is None
                  and failed['stdoutHex'] == failed['stderrHex'] == '', 'original unresolved timeout observation')
    audit.require(same_o0['passed'] and same_o0['artifactSha256'] == failed['artifactSha256'], 'byte-identical passing O0 control')
    original_cell = original_root / 'msdos386/deadlock-O1'
    diagnostic = extracted / 'diagnostic'
    replay, diagnosis = load(diagnostic / 'replay.json'), load(diagnostic / 'diagnosis.json')
    audit.require(diagnosis['sourceRevision'] == revision and diagnosis['focusedReplay'] == replay, 'diagnostic source/raw replay agreement')
    original_inventory = {path.name: audit.identity(path.read_bytes()) for path in original_cell.iterdir() if path.is_file()}
    audit.require(original_inventory == replay['originalInventory'], 'original failed cell remains unchanged')
    audit.require(set(replay['inputFiles']) == {'TEST.EXE', 'CWSDPMI.EXE', 'RUNNER.COM', 'RUN.BAT'}, 'complete focused replay input inventory')
    for name, record in replay['inputFiles'].items():
        raw = (diagnostic / name).read_bytes()
        audit.verify(raw, record, 'focused replay input identity')
        audit.require(raw == (original_cell / name).read_bytes(), 'focused replay unchanged input: ' + name)
    config = (original_root / 'dosbox.conf').read_bytes()
    audit.require(config == audit.CONFIGURATION and audit.digest(config) == replay['configurationSha256'], 'focused replay unchanged configuration')
    original_command, replay_command = failed['runner']['command'], replay['command']
    audit.require(len(original_command) == len(replay_command) == 10
                  and original_command[:5] == replay_command[:5] and original_command[6:] == replay_command[6:]
                  and replay_command[5].startswith('mount c '), 'focused replay changes only mounted fresh directory')
    audit.require(original_command[5] == 'mount c ' + replay['sourceDirectory'], 'original focused source directory')
    script = audit.source_file(repo, revision, 'scripts/test-occam-dos.py')
    calls = [node.value for node in ast.walk(ast.parse(script)) if isinstance(node, ast.Assign)
             and any(isinstance(target, ast.Name) and target.id == 'executed' for target in node.targets)]
    audit.require(len(calls) == 1 and isinstance(calls[0], ast.Call) and isinstance(calls[0].func, ast.Name)
                  and calls[0].func.id == 'run' and ast.literal_eval(calls[0].args[-1]) == replay['timeoutSeconds'] == 25,
                  'unchanged source-pinned emulator timeout')
    expected_guest = {'STDOUT.TXT': b'', 'STDERR.TXT': b'DEADLOCK\r\nabort!\r\n', 'RESULT.BIN': b'\x86\x00'}
    audit.require(replay['guestFiles'] == {name: data.hex() for name, data in expected_guest.items()}, 'independent focused guest expectation')
    for name, data in expected_guest.items():
        audit.require((diagnostic / name).read_bytes() == data, 'actual focused guest output: ' + name)
    audit.require(replay['exitCode'] == 0 and replay['timedOut'] is False
                  and replay['passed'] is True and replay['originalUnchanged'] is True and replay['inputsUnchanged'] is True,
                  'focused successful bounded replay receipt')
    audit.require(type(replay['elapsedSeconds']) in (int, float) and math.isfinite(replay['elapsedSeconds'])
                  and 0 < replay['elapsedSeconds'] < replay['timeoutSeconds'], 'focused observed bounded elapsed time')
    failures = []
    for opt in (0, 1):
        before, after = cell(original, 'bounds', opt), cell(retry, 'bounds', opt)
        audit.require(before['passed'] and not after['passed'] and after['runner']['timedOut']
                      and after['runner']['exitCode'] is None and after['dosResultHex'] is None
                      and after['stdoutHex'] == after['stderrHex'] == '', 'retry bounds timeout and earlier pass')
        filename = 'msdos386/bounds-O' + str(opt) + '/TEST.EXE'
        audit.require((original_root / filename).read_bytes() == (retry_root / filename).read_bytes(), 'identical bounds retry executable')
        audit.require(cell(retry, 'deadlock', opt)['passed'], 'retry deadlock observation')
        failures.append({'case': 'bounds', 'optimization': opt, 'sameExecutableAsPassingOriginal': True,
                         'artifactSha256': after['artifactSha256'], 'timedOut': True})
    baseline_dir = diagnostic / 'baseline'
    comparison = load(baseline_dir / 'comparison-inputs.json')
    inventory_bytes = audit.source_file(repo, revision, BASELINE_INVENTORY)
    prior_inventory = {row['path']: row for row in audit.load_json(gzip.decompress(inventory_bytes))['files']}
    for path, record in comparison['files'].items():
        audit.require(path in prior_inventory, 'baseline file in committed predecessor inventory')
        data = (baseline_dir / PurePosixPath(path).name).read_bytes()
        audit.verify(data, prior_inventory[path], 'actual authenticated predecessor file')
        audit.verify(data, record, 'recorded predecessor file')
    prior = load(baseline_dir / 'qualification.json')
    audit.require(prior['sourceRevision'] == BASELINE_SOURCE and prior['status'] == 'passed', 'retained predecessor source/pass')
    prior_cell = cell(prior, 'deadlock', 1)
    audit.require(prior_cell['passed'] and prior_cell['dosResultHex'] == '8600', 'predecessor deadlock observation')
    for name, data in expected_guest.items():
        audit.require((baseline_dir / name).read_bytes() == data, 'actual predecessor guest result')
    for name in ('CWSDPMI.EXE', 'RUNNER.COM', 'RUN.BAT'):
        audit.require((baseline_dir / name).read_bytes() == (diagnostic / name).read_bytes(), 'unchanged predecessor runner input')
    audit.require((baseline_dir / 'dosbox.conf').read_bytes() == config, 'unchanged predecessor configuration')
    return {'auditStatus': 'passed', 'focusedReplay': {'status': 'passed', 'elapsedSeconds': replay['elapsedSeconds'],
            'timeoutSeconds': replay['timeoutSeconds'], 'artifact': audit.identity((diagnostic / 'TEST.EXE').read_bytes()),
            'guestFiles': replay['guestFiles'], 'inputsIdenticalToFailedCell': True},
            'originalOccam': {'qualificationStatus': 'failed', 'passed': 63, 'cells': 64},
            'retryOccam': {'qualificationStatus': 'failed', 'passed': 62, 'cells': 64, 'failures': failures},
            'authenticatedPredecessorFiles': len(comparison['files']),
            'predecessorInventory': {'gitSource': revision, 'path': BASELINE_INVENTORY, **audit.identity(inventory_bytes)},
            'limit': 'Exact bytes establish these observations; the cause of the timed-out attempts remains unproven.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-dir', required=True, type=Path)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--revision', default=SOURCE)
    args = parser.parse_args()
    audit.require(re.fullmatch(r'[0-9a-f]{40}', args.revision), 'full expected source revision')
    args.repo, args.evidence_dir, args.output = args.repo.resolve(), args.evidence_dir.resolve(), args.output.resolve()
    audit.require(not args.output.exists(), 'fresh retained replay output required')
    args.output.mkdir(parents=True)
    result = {'auditStatus': 'failed', 'source': args.revision,
              'replayScript': audit.identity(Path(__file__).read_bytes()), 'errors': []}
    try:
        extracted, result['retention'] = extract(args.evidence_dir, args.output, args.revision)
        command = [sys.executable, str(Path(__file__).with_name('verify-dos-artifact.py')),
                   '--repo', str(args.repo), '--revision', args.revision,
                   '--local-matrix', 'node=' + str(extracted / 'qualification/node'),
                   '--controls', str(extracted / 'qualification/controls'),
                   '--occam-evidence', 'failed=' + str(extracted / 'qualification/occam-dos-original'),
                   '--occam-evidence', 'failed=' + str(extracted / 'qualification/occam-dos-retry'),
                   '--package', str(extracted / 'package/ack-wasm.zip'),
                   '--build-receipt', str(extracted / 'build/build-receipt.json'),
                   '--staging', str(extracted / 'native/staging'),
                   '--cpm-emulator', str(extracted / 'native/cpm-emu'),
                   '--dependency-receipt', str(extracted / 'dependencies/provisioning.json'),
                   '--output', str(args.output / 'independent-audit')]
        result['auditCommand'] = command
        with (args.output / 'independent-audit.log').open('w') as stream:
            process = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, timeout=600)
        result['auditExitCode'] = process.returncode
        audit.require(process.returncode == 0, 'relocated independent audit; see independent-audit.log')
        qualified = load(args.output / 'independent-audit/summary.json')
        audit.require(qualified['status'] == 'passed' and qualified['dosExecutionObservations'] == 104, 'complete relocated scoped audit')
        result['independentAudit'] = {'path': 'independent-audit/summary.json',
                                    **audit.identity((args.output / 'independent-audit/summary.json').read_bytes()),
                                    'status': qualified['status'], 'dosExecutionObservations': qualified['dosExecutionObservations'],
                                    'realControls': qualified['realControls']['status']}
        result['focusedReplayAndFailureHistory'] = focused_replay(extracted, args.repo, args.revision)
        result['auditStatus'] = 'passed'
        result['limits'] = ['Offline retained-byte audit only; no new compiler, browser or DOS executions.',
                            'Both failed 64-case Occam attempts retain their failed status.',
                            'Host emulator/SDK/shared-library binaries are not included; their recorded identities remain separate dependencies.']
    except Exception as error:
        result['errors'].append(str(error))
    (args.output / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: result.get(key) for key in ('auditStatus', 'source', 'retention', 'errors')}, indent=2))
    return 0 if result['auditStatus'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
