#!/usr/bin/env python3
"""Execute MIPS FEF stack/word-layout and its sqrt/decimal-reading callers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--qemu', default='qemu-mipsel')
    parser.add_argument('--output', type=Path, default=Path('.obj/mips-frexp'))
    args = parser.parse_args()
    staging, output = args.staging.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    report = {'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'scope': 'Exact IEEE words for normal/zero frexp, ldexp reconstruction, sqrt and decimal parsing; CPU emulation',
        'qemuVersion': subprocess.check_output([args.qemu, '--version'], text=True).splitlines()[0],
        'sources': {p: sha(ROOT / p) for p in ['mach/proto/mcg/treebuilder.c', 'mach/mips/mcg/table',
            'mach/mips/as/instructions.dat',
            'mach/mips/libem/fef8.s', 'tests/mips/frexp-runtime.c', 'scripts/test-mips-frexp.py']},
        'compilerSha256': sha(staging / 'lib/ack/linuxmips/mcg'),
        'assemblerSha256': sha(staging / 'lib/ack/linuxmips/as'),
        'runtimeSha256': {name: sha(staging / 'share/ack/linuxmips' / name) for name in ['libc.a', 'libem.a']},
        'cases': []}
    # Independent MIPS32 field encodings: opcode | rs | rt | msb | lsb.
    assembly = output / 'bitfields.s'
    obj = output / 'bitfields.o'
    assembly.write_text('.sect .text\next r7,r5,20,11\nins r5,at,20,11\n')
    subprocess.run([str(staging / 'lib/ack/linuxmips/as'), '-o', str(obj), str(assembly)], check=True)
    data = obj.read_bytes()
    base, memory_size, offset, length, alignment = struct.unpack_from('<5I', data, 20)
    expected = struct.pack('<II', 0x7ca75500, 0x7c25f504)
    report['assembler'] = {'actualHex': data[offset:offset+length].hex(),
        'expectedHex': expected.hex(), 'passed': data[offset:offset+length] == expected}
    for opt in (0, 1):
        for negative in (False, True):
            directory = output / f'O{opt}-negative{int(negative)}'
            directory.mkdir(exist_ok=True)
            (directory / 'main.c').write_bytes((ROOT / 'tests/mips/frexp-runtime.c').read_bytes())
            command = [str(staging / 'bin/ack'), '-mlinuxmips', '-O' + str(opt),
                '-DWRONG_EXPECTATION=' + str(int(negative)), '-o', 'program.exe', 'main.c']
            compiled = subprocess.run(command, cwd=directory,
                env=os.environ | {'ACKDIR': str(staging)}, capture_output=True, timeout=60)
            row = {'optimization': opt, 'negativeControl': negative, 'compileCommand': command,
                'compileExitCode': compiled.returncode,
                'compileLog': (compiled.stdout + compiled.stderr).decode(errors='replace'), 'passed': False}
            if compiled.returncode == 0:
                image = directory / 'program.exe'
                row['artifactSha256'] = sha(image)
                run = subprocess.run([args.qemu, str(image)], capture_output=True, timeout=30)
                expected = b'' if negative else b'MIPS frexp runtime: passed\n'
                row.update(exitCode=run.returncode, stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex(),
                    expectedStdoutHex=expected.hex(),
                    passed=run.returncode == (1 if negative else 0) and run.stdout == expected and not run.stderr)
            report['cases'].append(row)
            print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
            if not row['passed']:
                print(json.dumps(row), flush=True)
    report['passed'] = report['assembler']['passed'] and all(row['passed'] for row in report['cases'])
    (output / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
