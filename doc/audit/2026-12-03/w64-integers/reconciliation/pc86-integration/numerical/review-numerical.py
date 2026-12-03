#!/usr/bin/env python3
"""Read-only W64 receipt audit. Does not compile, run guest code, or extract ZIPs."""
import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
import hashlib
import itertools
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import zipfile

PR = '53493b99d0c7ebe9825f8f5f2930c0461c54d8b4'
PUSH = '2bb507e47fb596ac3484b3312cafc6d5ddc727f9'
TREE = 'beb057a9e7f3204e1446e94450f2329f678ad632'
ZIP_SHA = '0028666bd3d72ffc7f622a2de95f83ce81403b4818fcc7e78880b428bb4e906e'
ZIP_SIZE = 2069235
EMPTY = hashlib.sha256(b'').hexdigest()
TARGETS = ['linux386', 'linux68k']
LEVELS = [0, 1, 6]
RUNNERS = {'linux386': 'qemu-i386', 'linux68k': 'qemu-m68k'}
ROOT = '/home/runner/work/ack/ack'
STAGING = ROOT + '/.obj/staging'
ARTROOT = ROOT + '/.obj/c-runtime/'
CRASH = re.compile(r'died (?:with|on) signal|signal [0-9]+|segmentation fault|'
                   r'floating point exception|illegal instruction|core dumped|'
                   r'AddressSanitizer|UndefinedBehaviorSanitizer|runtime error:|'
                   r'assertion.*failed|\baborted\b|\bbus error\b', re.I)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pure_definitions(source, names):
    """Use only explicitly selected, inspected pure generator definitions."""
    parsed = ast.parse(source)
    selected = []
    for node in parsed.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names:
            selected.append(node)
        elif isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) and t.id in names for t in node.targets):
            selected.append(node)
    ns = {}
    exec(compile(ast.Module(body=selected, type_ignores=[]), '<pinned-pure-fixtures>', 'exec'), ns)
    return ns


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', default='/tmp/ack-963865bfbe75')
    parser.add_argument('--zip', default='/tmp/ack-w64-final-963865bfbe75/gates/numerical-pr-53493.zip')
    parser.add_argument('--output', default='/tmp/ack-w64-final-963865bfbe75/gates/numerical-pr-review.json')
    args = parser.parse_args()
    counts = Counter()
    result = {
        'schema': 'ack-independent-w64-numerical-audit-v1',
        'observedAtUtc': datetime.now(timezone.utc).isoformat(),
        'passed': False,
        'artifact': {'id': 15755281006, 'runId': 47157527520, 'jobId': 144435546105,
                     'name': 'ack-c-runtime-' + PR, 'sha256': ZIP_SHA, 'bytes': ZIP_SIZE},
        'sources': {'eventHead': PUSH, 'actualHarnessCheckout': PR, 'actualCompilerSource': PR,
                    'tree': TREE, 'actualSourceMethod': 'Retained git-derived wide-integers source/compilerSource identities; clean status; constants harness identity.',
                    'fullJobLogRetrieval': 'Unavailable: connector returned Transport closed; not used as source evidence.'},
        'scope': 'W64 long long values on existing 32-bit linux386/linux68k targets; retained numerical and diagnostic receipts only.',
        'limitations': [
            'No compiler or guest rerun; observed exit status and timeouts are retained execution receipts, cross-checked against raw captured streams.',
            'The compiler and qemu executables are not retained in this compact artifact. Their reported identities are checked for consistency, not rehashed from executable bytes.',
            'Only W64 numerical/constant suites receive this independent raw-content audit; other successful numerical-job stages are workflow evidence.',
            'Pure fixture generator definitions from the pinned source are evaluated to verify retained generated text and expected bytes. This is not a new independent language-conformance run.',
            'No native 64-bit target/backend, browser execution, broad SC01 completion, or MINIX qualification is inferred.'
        ]}

    def check(value, message):
        counts['assertions'] += 1
        if not value:
            raise AssertionError(message)

    def git_bytes(path, revision=PR):
        return subprocess.check_output(['git', '-C', args.repo, 'show', revision + ':' + path])

    audited = {}
    verified_records = set()
    try:
        raw = Path(args.zip).read_bytes()
        check(len(raw) == ZIP_SIZE and sha(raw) == ZIP_SHA, 'artifact ZIP identity')
        for revision in (PUSH, PR):
            tree = subprocess.check_output(['git', '-C', args.repo, 'rev-parse', revision + '^{tree}'], text=True).strip()
            check(tree == TREE, revision + ' exact tree')
        result['sources']['prAndPushFullTreeEqualityVerifiedLocally'] = True
        with zipfile.ZipFile(args.zip) as z:
            names = z.namelist()
            check(len(names) == len(set(names)), 'duplicate ZIP members')
            check(all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts for n in names), 'safe ZIP member paths')

            def read(name):
                data = z.read(name)
                audited[name] = {'bytes': len(data), 'sha256': sha(data)}
                return data

            def record(base, rec):
                path = base + '/' + rec['path']
                data = read(path)
                check(len(data) == rec['bytes'] and sha(data) == rec['sha256'], 'record bytes/hash: ' + path)
                verified_records.add(path)
                return data

            check(read('source-status.txt') == b'', 'clean uploaded source status')
            wide = json.loads(read('wide-integers/qualification.json'))
            check(wide['schemaVersion'] == 1, 'wide schema')
            for key in ('source', 'compilerSource'):
                check(wide[key] == {'root': ROOT, 'revision': PR, 'tree': TREE, 'dirty': False,
                                   'status': [], 'trackedDiffSha256': EMPTY}, 'wide exact clean ' + key)
            check(wide['staging'] == STAGING, 'staging root')
            check(wide['targets'] == TARGETS and wide['optimizations'] == LEVELS, 'wide target/optimization scope')
            sources = {path: git_bytes(path) for path in wide['harnessSources']}
            for path, digest in wide['harnessSources'].items():
                check(sha(sources[path]) == digest, 'pinned harness source ' + path)
            counts['pinnedWideHarnessSources'] = len(sources)
            defs = pure_definitions(sources['scripts/test-wide-integers.py'].decode(),
                                    {'MASK', 'MINIMUM', 'MAXIMUM', 'LEGACY', 'literal', 'Program', 'programs'})
            generated = defs['programs']()
            legacy = defs['LEGACY']
            fixtures = [*generated, *['legacy-' + x for x in legacy]]
            check(wide['fixtures'] == fixtures and len(fixtures) == 14, 'complete fourteen-fixture membership')
            membership = [(c['target'], c['optimization'], c['fixture']) for c in wide['cases']]
            check(len(membership) == len(set(membership)) == 84, 'wide unique 84 cells')
            check(set(membership) == set(itertools.product(TARGETS, LEVELS, fixtures)), 'wide complete Cartesian product')
            runners = {}
            per_fixture_output = {}
            for row in wide['cases']:
                target, level, fixture = row['target'], row['optimization'], row['fixture']
                base = 'wide-integers/%s-O%d-%s' % (target, level, fixture)
                cwd = ARTROOT + base
                image = cwd + '/program.bin'
                flags = ['-m' + target, '-O' + str(level)]
                if fixture.startswith('legacy-'):
                    src_name = fixture[7:] + ',e,.c'
                    expected = b'@@FINISHED\n'
                    expected_sources = {src_name: sources['tests/plat/long-long/' + src_name],
                                        'test.c': sources['tests/plat/lib/test.c'], 'test.h': sources['tests/plat/lib/test.h']}
                    commands = [[STAGING + '/bin/ack', *flags, '-I.', '-c', '-o', 'fixture.o', src_name],
                                [STAGING + '/bin/ack', *flags, '-I.', '-c', '-o', 'test.o', 'test.c'],
                                [STAGING + '/bin/ack', *flags, '-.e', '-o', image, 'fixture.o', 'test.o']]
                else:
                    source, expected, helpers = generated[fixture]
                    expected_sources = {'fixture.c': source.encode(), 'observe.h': sources['tests/wide-integers/observe.h']}
                    extra = []
                    if helpers:
                        expected_sources['call-helpers.c'] = sources['tests/wide-integers/call-helpers.c']
                        extra.append('call-helpers.c')
                    endian = ['-DWIDE_BIG_ENDIAN'] if target == 'linux68k' else []
                    commands = [[STAGING + '/bin/ack', *flags, *endian, '-I.', '-o', image, 'fixture.c', *extra]]
                expected_sources['expected.stdout'] = expected
                check(set(row['sources']) == set(expected_sources), 'wide fixture file membership ' + base)
                for name, content in expected_sources.items():
                    retained = read(base + '/' + name)
                    check(retained == content and sha(retained) == row['sources'][name], 'wide pinned/generated source bytes ' + base + '/' + name)
                    counts['wideSourceInstances'] += 1
                check(row['expectedStdoutHex'] == expected.hex(), 'wide expected output ' + base)
                check([c['command'] for c in row['compile']] == commands, 'wide compile command scope ' + base)
                artifact = read(base + '/program.bin')
                check(bool(artifact) and sha(artifact) == row['artifactSha256'], 'wide binary hash ' + base)
                counts['wideBinaries'] += 1
                check(row['runner']['path'] == '/usr/bin/' + RUNNERS[target], 'wide runner target ' + base)
                check(re.fullmatch('[0-9a-f]{64}', row['runner']['sha256']) is not None, 'runner digest shape')
                if target in runners:
                    check(runners[target] == row['runner'], 'runner consistency ' + target)
                runners[target] = row['runner']
                check(row['run']['command'] == [row['runner']['path'], image], 'wide execution command ' + base)
                for index, command in enumerate([*row['compile'], row['run']]):
                    check(command['cwd'] == cwd and command['timeoutSeconds'] == 60, 'wide command cwd/timeout ' + base)
                    check(command['returnCode'] == 0 and command['timedOut'] is False, 'wide successful command ' + base)
                    for stream in ('stdout', 'stderr'):
                        path = command[stream + 'Path']
                        check(path.startswith(cwd + '/'), 'wide stream path scope')
                        data = read(path[len(ARTROOT):])
                        check(sha(data) == command[stream + 'Sha256'] and data.hex() == command[stream + 'Hex'], 'wide stream bytes/hash/hex ' + path)
                        counts['wideStreams'] += 1
                    counts['wideCommands'] += 1
                stdout = read(base + '/execute.stdout')
                stderr = read(base + '/execute.stderr')
                check(stdout == expected and stderr == b'', 'wide actual output matches oracle ' + base)
                check(row['passed'] is True and 'failureStage' not in row, 'wide success agrees with receipt ' + base)
                if fixture == 'oracle-control':
                    control = row['oracleNegativeControl']
                    wrong = expected.replace(b'0000000000000011', b'0000000000000012')
                    check(control == {'wrongExpectedStdoutHex': wrong.hex(), 'acceptedCorrectOutput': True,
                                      'rejectedWrongExpectedOutput': True}, 'oracle control report')
                    check(stdout == expected and stdout != wrong, 'oracle wrong expectation actually rejected')
                    counts['oracleNegativeControls'] += 1
                if fixture in per_fixture_output:
                    check(per_fixture_output[fixture] == stdout, 'wide cross-target/optimization output consistency')
                per_fixture_output[fixture] = stdout
            check(wide['requiredCells'] == wide['passedCells'] == 84 and wide['failedCells'] == 0 and wide['passed'] is True, 'wide aggregate counts')
            counts['wideCells'] = len(membership)
            result['wideIntegers'] = {'targets': TARGETS, 'optimizations': LEVELS, 'fixtures': fixtures,
                                      'passedCells': len(membership), 'runnerReceipts': runners,
                                      'oracleNegativeControls': counts['oracleNegativeControls']}

            constant_source = git_bytes('tests/wide-integers/constant-errors.py')
            const_defs = pure_definitions(constant_source.decode(), {'WIDTH_CHECK', 'cases'})
            invalid, accepted = const_defs['cases']()
            width_check = const_defs['WIDTH_CHECK']
            frontend_cases = [({'name': 'required-widths', 'expression': 'sizeof(int) == 4 && sizeof(long long) == 8',
                               'expected': '1', 'group': 'model'}, False)]
            frontend_cases += [(dict(c, group='evaluated-invalid'), True) for c in invalid]
            frontend_cases += [(c, False) for c in accepted]
            check(len(invalid) == 48 and len(accepted) == 96, 'constant pinned case cardinalities')
            constants = []
            for target in TARGETS:
                base = 'wide-constants-' + target
                report = json.loads(read(base + '/report.json'))
                check(report['schema'] == 'ack-wide-integer-constant-errors-v1' and report['platform'] == target, 'constants scope ' + target)
                identity = report['harness_source']
                check(identity['head'] == PR and identity['tree'] == TREE and identity['status'] == [] and identity['tracked_diff_sha256'] == EMPTY, 'constants clean source ' + target)
                check(identity['script'] == {'path': ROOT + '/tests/wide-integers/constant-errors.py', 'bytes': len(constant_source), 'sha256': sha(constant_source)}, 'constants pinned harness bytes')
                check(report['compiler_source'] == {'declared_revision': PR, 'binding': 'caller-declared; not inferred from the harness checkout'}, 'constants declared compiler source')
                check(report['required_model'] == {'int_bytes': 4, 'long_long_bytes': 8} and report['execution_requested'] is True, 'constants required data model/execution')
                check(report['compiler_files_before'] == report['compiler_files_after'] and report['compiler_files_stable'] is True, 'constants compiler receipt stability')
                for f in report['compiler_files_before']:
                    check(f['path'].startswith(STAGING + '/'), 'compiler inventory scope')
                    name = f['path'][len(STAGING) + 1:]
                    inventory = wide['stagingInventory'][name]
                    check((f['bytes'], f['sha256']) == (inventory['bytes'], inventory['sha256']), 'constant/wide compiler inventory agreement ' + name)
                    counts['compilerFileReceiptComparisons'] += 1
                check(len(report['cases']) == 147 and len({c['name'] for c in report['cases']}) == 147, 'constants unique cases')
                check(len(report['commands']) == 149, 'constants command count')
                command_data = []
                for command in report['commands']:
                    check(command['cwd'] == ARTROOT + base + '/work' and command['ACKDIR'] == STAGING, 'constants command environment')
                    check(command['capture_stable'] is True and command['timed_out'] is False and command['timeout_seconds'] == 30, 'constant process healthy capture/timeout')
                    stdout, stderr = (record(base, command[s]) for s in ('stdout', 'stderr'))
                    decoded = stderr.decode('utf-8', errors='replace')
                    check(command['stderr_text'] == decoded, 'retained decoded diagnostic text')
                    check(command['signal_or_sanitizer_failure'] is False and CRASH.search(decoded) is None, 'no signal/sanitizer/crash diagnostic')
                    check(isinstance(command['returncode'], int) and command['returncode'] >= 0, 'constants no signal exit')
                    command_data.append((stdout, stderr))
                    counts['constantStreams'] += 2
                for index, (expected_case, rejected) in enumerate(frontend_cases):
                    case = report['cases'][index]
                    for key, value in expected_case.items():
                        check(case[key] == value, 'pinned constant fixture metadata ' + expected_case['name'])
                    name = expected_case['name']
                    check(case['stage'] == 'frontend-readable-em' and case['expected_outcome'] == ('reject' if rejected else 'accept'), 'constant frontend outcome ' + name)
                    check(case['command'] == index and case['passed'] is True, 'constant case command association')
                    if rejected and 'declaration' in expected_case:
                        body = expected_case['declaration'] + 'int main(void) { return (int)(' + expected_case['expression'] + '); }\n'
                    elif rejected:
                        body = 'long long value = (' + expected_case['expression'] + ');\nint main(void) { return 0; }\n'
                    else:
                        body = 'int main(void) { return ((' + expected_case['expression'] + ') != (' + expected_case['expected'] + ')); }\n'
                    source_bytes = record(base, case['source'])
                    check(source_bytes == (width_check + body).encode(), 'pinned generated constant source ' + name)
                    command = report['commands'][index]
                    work = ARTROOT + base + '/work/'
                    check(command['argv'] == [STAGING + '/bin/ack', '-m' + target, '-c.e', '-o', work + name + '.e', work + name + '.c'], 'constant frontend command ' + name)
                    if rejected:
                        check(command['returncode'] > 0 and expected_case['diagnostic'] in command_data[index][1].decode('utf-8', errors='replace'), 'actual expected rejection diagnostic ' + name)
                    else:
                        check(command['returncode'] == 0 and 'artifact' in case, 'actual accepted frontend case ' + name)
                    if 'artifact' in case:
                        artifact = record(base, case['artifact'])
                        check(bool(artifact), 'nonempty frontend artifact ' + name)
                        counts['constantArtifacts'] += 1
                    counts['constantFrontendRejects' if rejected else 'constantFrontendAccepts'] += 1
                    counts['constantSourceInstances'] += 1
                runtime_source = width_check + 'int main(void) {\n'
                for index, case in enumerate(accepted, 1):
                    runtime_source += '  /* ' + case['name'] + ' */\n'
                    runtime_source += '  if ((' + case['expression'] + ') != (' + case['expected'] + ')) return ' + str(index) + ';\n'
                runtime_source += '  return 0;\n}\n'
                for index, level in enumerate((0, 6)):
                    case = report['cases'][145 + index]
                    name = 'accepted-runtime-O' + str(level)
                    check(case['name'] == name and case['stage'] == 'linked-runtime' and case['optimization'] == '-O' + str(level), 'linked runtime membership')
                    check(case['assertion_order'] == [c['name'] for c in accepted], 'linked 96-assertion membership/order')
                    check(record(base, case['source']) == runtime_source.encode(), 'pinned linked runtime source')
                    check(case['expected_exit'] == 0 and case['expected_stdout_hex'] == case['expected_stderr_hex'] == '', 'linked runtime expected outcomes')
                    build_index, run_index = 145 + index * 2, 146 + index * 2
                    check(case['build_command'] == build_index and case['run_command'] == run_index, 'linked runtime command association')
                    work = ARTROOT + base + '/work/'
                    build, run = report['commands'][build_index], report['commands'][run_index]
                    check(build['argv'] == [STAGING + '/bin/ack', '-m' + target, '-O' + str(level), '-o', work + name, work + 'accepted-runtime.c'], 'linked runtime build command')
                    check(run['argv'] == [RUNNERS[target], work + name], 'linked runtime execution command')
                    check(build['returncode'] == run['returncode'] == 0 and command_data[run_index] == (b'', b''), 'linked runtime actual zero exit/empty streams')
                    check(case['passed'] is True and bool(record(base, case['artifact'])), 'linked runtime passed artifact')
                    counts['constantRuntimeChecks'] += 1
                    counts['constantArtifacts'] += 1
                    counts['constantSourceInstances'] += 1
                calculated = {'checks': 147, 'frontend_rejections': len(invalid), 'frontend_acceptances': len(accepted) + 1, 'runtime_checks': 2, 'failures': 0}
                check(report['counts'] == calculated and report['status'] == 'passed' and report['failures'] == [], 'constant aggregate status/counts')
                constants.append({'target': target, **calculated, 'linkedAssertionsPerRun': len(accepted)})
                counts['constantCommands'] += len(report['commands'])
            counts['pinnedConstantHarnessSources'] = 1
            result['constantDiagnostics'] = constants
            counts['compilerInventoryEntries'] = len(wide['stagingInventory'])
            # Retain hashes of all W64 ZIP members, including intermediate objects
            # not individually hash-bound by the originating report.
            for name in names:
                if name.startswith(('wide-integers/', 'wide-constants-linux386/', 'wide-constants-linux68k/')):
                    read(name)
            result['auditedMemberInventory'] = dict(sorted(audited.items()))
            counts['auditedUniqueZipMembers'] = len(audited)
            counts['constantRecordBytesHashBoundUniqueMembers'] = len(verified_records)
            result['artifact']['zipMembers'] = len(names)
            result['artifact']['auditedW64MemberBytes'] = sum(r['bytes'] for n, r in audited.items() if n != 'source-status.txt')
            result['passed'] = True
    except Exception as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    result['counts'] = dict(counts)
    result['auditor'] = {'path': Path(__file__).name, 'sha256': sha(Path(__file__).read_bytes())}
    Path(args.output).write_text(json.dumps(result, indent=2) + '\n')
    summary = {k: v for k, v in result.items() if k != 'auditedMemberInventory'}
    Path(args.output).with_name('numerical-pr-review-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'auditedMemberInventory'}, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
