#!/usr/bin/env python3
"""Compile-and-run regression tests for em_pc's Turbo Pascal / ISO 10206
extensions (tests/pascal-extensions).

Every NAME.p with a NAME.out must compile for em44 and print exactly NAME.out
under the EM interpreter. NAME.in supplies standard input, NAME.arg is
passed as the first file argument and NAME.err specifies expected standard
error. By default all three are absent and standard error must be empty.
Programs listed in SILENT are compiled with the given options and must exit
with status 0 without output.  Programs listed in TRAPS must compile and then stop with a run-time error
whose message contains the given text.  Programs listed in REJECTS must fail
to compile with all of the given diagnostics, with the given compiler
options.
A NAME.units file lists user units (NAME.pas files beside the test) that are
compiled separately with -c and linked into NAME; the program imports their
interfaces with "uses". A matching NAME.c supplies a C fixture at link time.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / 'tests' / 'pascal-extensions'

TRAPS = {
    'case_trap': 'case',
    'inc_range': 'range',
    # the trap message names the source file: data block 1 holds it
    'trap_name': 'trap_name.p',
}

SILENT = {'gotomain'}

OPTIONS = {
    'gotomain': ['-Rpc-s'],
    'strict_stderr': ['-Rpc-s'],
}

REJECTS = {
    'neg_case_overlap': ([], ['multiple case entry']),
    'neg_case_empty': ([], ['empty case label range']),
    'neg_hex': ([], ['hexadecimal digit expected after $']),
    'neg_inc_const': ([], ['"inc"']),
    'neg_break': ([], ['"break": not inside a loop', '"continue": not inside a loop']),
    'neg_string_type': ([], ['"foo": not a string type',
                             'string length must be an integer constant',
                             '"integer": not a string type']),
    'neg_const_par': ([], ['assignment to a const parameter']),
    # -s: standard ISO 7185 Pascal turns all extensions off again
    'neg_strict': (['-Rpc-s'], ['garbage char _', 'hexadecimal constant is not standard Pascal',
                            'case label range is not standard Pascal',
                            'standard input/output not defined']),
    'neg_strict_strings': (['-Rpc-s'], ['identifier "string" not declared',
                                        'identifier "length" not declared',
                                        'identifier "high" not declared',
                                        # ISO 6.4.5: strings must have equal lengths
                                        '"<": incompatible types']),
    'neg_strict_builtins': (['-Rpc-s'], ['identifier "random" not declared',
                                         'identifier "sizeof" not declared',
                                         'identifier "inttostr" not declared',
                                         'identifier "copy" not declared',
                                         'identifier "upcase" not declared',
                                         'identifier "paramcount" not declared',
                                         'identifier "byte" not declared']),
    'neg_strict_ext2': (['-Rpc-s'], ['uses clause is not standard Pascal',
                                     'typed constant is not standard Pascal',
                                     'identifier "double" not declared',
                                     'initialized variable is not standard Pascal',
                                     'const parameter is not standard Pascal',
                                     'empty parameter list is not standard Pascal',
                                     '"and": illegal operand type(s)']),
    'neg_strict_iso_deviance': (['-Rpc-s'], ['separator required between number and identifier',
                                             'already used in this record scope',
                                             '"IN": left operand must be an ordinal',
                                             'type incompatibility in parameter 1',
                                             'declared but never defined']),
}


def run(command, env, stdin=None, cwd=None):
    return subprocess.run([str(c) for c in command], env=env, cwd=cwd, input=stdin,
                          capture_output=True, timeout=120)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--em-interpreter', type=Path)
    parser.add_argument('--target', default='em44')
    args = parser.parse_args()
    staging = args.staging.resolve()
    em_int = (args.em_interpreter or staging / 'lib/ack/em_int').resolve()
    ack = staging / 'bin/ack'
    env = os.environ | {'ACKDIR': str(staging)}
    failures = []
    count = 0

    with tempfile.TemporaryDirectory(prefix='pascal-extensions-') as tmp:
        tmp = Path(tmp)

        def compile_(name, options=()):
            image = tmp / (name + '.out')
            objects = []
            units = TESTS / (name + '.units')
            if units.exists():
                for unit in units.read_text().split():
                    obj = tmp / (unit + '.o')
                    result = run([ack, '-m' + args.target, '-c', *options,
                                  TESTS / (unit + '.pas'), '-o', obj], env, cwd=tmp)
                    if result.returncode != 0:
                        return result, image
                    objects.append(obj)
            companion = TESTS / (name + '.c')
            if companion.exists():
                obj = tmp / (name + '-fixture.o')
                result = run([ack, '-m' + args.target, '-c', companion, '-o', obj], env, cwd=tmp)
                if result.returncode != 0:
                    return result, image
                objects.append(obj)
            result = run([ack, '-m' + args.target, *options, TESTS / (name + '.p'),
                          *objects, '-o', image], env, cwd=tmp)
            return result, image

        for source in sorted(TESTS.glob('*.p')):
            name = source.stem
            expected = source.with_suffix('.out')
            if name in REJECTS:
                options, messages = REJECTS[name]
                result, _ = compile_(name, options)
                text = (result.stdout + result.stderr).decode(errors='replace')
                missing = [m for m in messages if m not in text]
                if result.returncode == 0 or missing:
                    failures.append('%s: expected compile failure with %r, got exit %d:\n%s'
                                    % (name, missing or messages, result.returncode, text))
                else:
                    print('ok  %-18s rejected: %s' % (name, '; '.join(messages)))
                count += 1
                continue
            result, image = compile_(name, OPTIONS.get(name, ()))
            if result.returncode != 0:
                failures.append('%s: compile failed:\n%s'
                                % (name, (result.stdout + result.stderr).decode(errors='replace')))
                count += 1
                continue
            stdin_path = source.with_suffix('.in')
            stdin = stdin_path.read_bytes() if stdin_path.exists() else b''
            cmd = [em_int, image]
            file_arg = source.with_suffix('.arg')
            if file_arg.exists():
                (tmp / file_arg.name).write_bytes(file_arg.read_bytes())
                cmd.append(file_arg.name)
            executed = run(cmd, env, stdin=stdin, cwd=tmp)
            output = executed.stdout.decode(errors='replace')
            diagnostics = executed.stderr.decode(errors='replace')
            if name in SILENT:
                if executed.returncode != 0 or output or diagnostics:
                    failures.append('%s: expected silent exit 0, got exit %d\nstdout: %s\nstderr: %s'
                                    % (name, executed.returncode, output, diagnostics))
                else:
                    print('ok  %-18s exits 0 silently' % name)
            elif name in TRAPS:
                want = TRAPS[name]
                if executed.returncode == 0 or 'not reached' in output or \
                        want not in (output + diagnostics).lower():
                    failures.append('%s: expected a run-time trap mentioning %r, got exit %d\n'
                                    'stdout: %s\nstderr: %s'
                                    % (name, want, executed.returncode, output, diagnostics))
                else:
                    print('ok  %-18s traps: %s' % (name, diagnostics.strip().splitlines()[-1:]))
            elif expected.exists():
                want = expected.read_text()
                err_file = source.with_suffix('.err')
                want_err = err_file.read_text() if err_file.exists() else ''
                if executed.returncode != 0 or output != want or diagnostics != want_err:
                    failures.append('%s: exit %d\nstdout expected %r, got %r\nstderr expected %r, got %r'
                                    % (name, executed.returncode, want, output, want_err, diagnostics))
                else:
                    print('ok  %-18s output matches' % name)
            else:
                failures.append('%s: no expected output and not listed as trap/reject' % name)
            count += 1

    for failure in failures:
        print('FAIL ' + failure, file=sys.stderr)
    print('%d/%d Pascal extension tests passed' % (count - len(failures), count))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
