#!/usr/bin/env python3
"""Check historical CPEM signed token limits, wider literals and diagnostics."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', required=True, type=Path)
    parser.add_argument('--runner', required=True, type=Path)
    parser.add_argument('--em-headers', required=True, type=Path)
    parser.add_argument('--target', choices=['em24', 'em44'], action='append')
    parser.add_argument('--output', type=Path, default=Path('.obj/cpem-literals'))
    args = parser.parse_args()
    stage, runner, out = args.staging.resolve(), args.runner.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    env = os.environ | {'ACKDIR': str(stage)}
    ack = stage / 'bin/ack'
    sources = ['lang/a68s/cpem/cpem.p', 'tests/a68-bootstrap/pc_size.h',
        'tests/a68-bootstrap/ini-adapter.c', 'tests/a68-bootstrap/integer-literals.p.in',
        'scripts/test-cpem-literals.py']
    report = {
        'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
        'sourcesSha256': {p: sha(ROOT / p) for p in sources},
        'toolsSha256': {str(p): sha(p) for p in [runner, ack, stage / 'lib/ack/em_pc',
            stage / 'lib/ack/em_opt', stage / 'lib/ack/em_decode', stage / 'lib/ack/em_ass']},
        'runtimeSha256': {}, 'commands': [], 'cases': []}

    def run(label, command, directory, data=None, stdout_file=None):
        command = [str(p) for p in command]
        result = subprocess.run(command, cwd=directory, env=env, input=data,
            capture_output=True, timeout=30)
        report['commands'].append({'step': label, 'argv': command,
            'exitCode': result.returncode, 'stdoutHex': result.stdout.hex(), 'stderrHex': result.stderr.hex()})
        if stdout_file:
            stdout_file.write_bytes(result.stdout)
        if result.returncode:
            raise RuntimeError(label + ' failed: ' + result.stderr.decode(errors='replace'))
        return result

    try:
        inc = out / 'include'
        inc.mkdir(exist_ok=True)
        for name in ['em_spec.h', 'em_mnem.h', 'em_pseu.h']:
            source = args.em_headers.resolve() / name
            shutil.copy2(source, inc / name)
            report['sourcesSha256'][str(source)] = sha(source)
        shutil.copy2(ROOT / 'tests/a68-bootstrap/pc_size.h', inc / 'pc_size.h')
        original = (ROOT / 'lang/a68s/cpem/cpem.p').read_bytes()
        old = b'{$s+ : test conformancy to standard}'
        assert original.count(old) == 1
        compiler_source = out / 'cpem.p'
        compiler_source.write_bytes(original.replace(old, b'{$s- : retain the historical assertion syntax}'))
        for target in args.target or ['em44']:
            word = 2 if target == 'em24' else 4
            sizes = [4, 8, 18 if word == 2 else 28, 1024, 32, word, word, word, 4]
            report['runtimeSha256'][target] = {name: sha(stage / 'share/ack' / target / name)
                for name in ['libpascal.a', 'libc.a', 'libsys.a', 'libend.a', 'pascal.m']}
            compiler = out / ('cpem-' + target)
            run('build ' + target, [ack, '-m' + target, '-O1', '-P', '-DSTANDARD=1', '-DCHL',
                '-I' + str(inc), '-I' + str(ROOT / 'h'), '-o', compiler, compiler_source], out)
            maximum = (1 << (word * 8 - 1)) - 1
            template = (ROOT / 'tests/a68-bootstrap/integer-literals.p.in').read_text()
            for key, value in {'WORD_MAX': maximum, 'MAX_TENS': maximum // 10,
                    'MAX_UNITS': maximum % 10, 'MIN_HALF': -(maximum // 2 + 1)}.items():
                template = template.replace('@' + key + '@', str(value))
            cases = [('positive', template.replace('@CHECKS@', '16'), None),
                     ('wrong-oracle', template.replace('@CHECKS@', '17'), None)]
            for value in ['2147483648', '+2147483648', '-2147483648', '2147483649']:
                cases.append(('range-' + value.replace('+', 'plus').replace('-', 'minus'),
                    '{$d+}\nprogram limit(output);begin writeln(' + value + ')end.\n', 9))
            for opt in (0, 1):
                for name, source, diagnostic in cases:
                    directory = out / f'{target}-{name}-O{opt}'
                    directory.mkdir(exist_ok=True)
                    src, err, compact = [directory / ('main' + ext) for ext in ['.p', '.err', '.k']]
                    src.write_text(source)
                    control = ''.join(str(size) + '\n' for size in sizes) + 'main.p\no' + str(opt) + '.\n'
                    err.write_text(control)
                    result = run('emit ' + directory.name, [runner, compiler, compact, err], directory, source.encode())
                    diagnostics = err.read_text()
                    row = {'target': target, 'optimization': opt, 'case': name, 'sourceSha256': sha(src),
                        'compilerSha256': sha(compiler), 'compactEmSha256': sha(compact),
                        'sizeControls': sizes, 'diagnostics': diagnostics, 'passed': False}
                    if diagnostic is not None:
                        codes = [int(line.split()[0]) for line in diagnostics.splitlines() if line.strip()]
                        row['passed'] = codes == [diagnostic] and not result.stdout and not result.stderr
                    elif not diagnostics:
                        optimized, decoded, adapted = [directory / ('main' + ext) for ext in ['.m', '-opt.e', '-adapted.e']]
                        run('resolve EXC ' + directory.name, [stage / 'lib/ack/em_opt', '-ml10', compact], directory,
                            stdout_file=optimized)
                        result = run('decode ' + directory.name, [stage / 'lib/ack/em_decode', optimized], directory,
                            stdout_file=decoded)
                        adapted.write_bytes(result.stdout.replace(b'$m_a_i_n', b'$_m_a_i_n').replace(b'$_ini', b'$_c68ini'))
                        binary = directory / 'program.out'
                        run('link ' + directory.name, [ack, '-m' + target, '-O' + str(opt), '-.p',
                            '-I' + str(ROOT / 'lang/pc/include'), '-I' + str(ROOT / 'h'), '-o', binary,
                            adapted, ROOT / 'tests/a68-bootstrap/ini-adapter.c'], directory)
                        result = run('execute ' + directory.name, [runner, binary], directory)
                        expected = b'CPEM integer literals passed\n' if name == 'positive' else b'CPEM integer literals rejected expectation\n'
                        row.update(artifactSha256=sha(binary), stdoutHex=result.stdout.hex(), stderrHex=result.stderr.hex(),
                            passed=result.stdout == expected and not result.stderr)
                    messages = directory / 'int.mess'
                    if messages.exists():
                        row['interpreterMessages'] = messages.read_text()
                        row['passed'] = row['passed'] and not any(text in row['interpreterMessages'] for text in
                            ['Trap occurred', 'Returned function result too small', 'Actual memory contains mixed information'])
                    report['cases'].append(row)
                    print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
        report['passed'] = all(row['passed'] for row in report['cases'])
    except Exception as error:
        report.update(passed=False, error=str(error))
        raise
    finally:
        (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
