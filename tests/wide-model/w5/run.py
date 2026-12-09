#!/usr/bin/env python3
"""Drive ACK C -> compact EM -> real mcg -> ELF oracle -> Linux user QEMU."""
import argparse
from pathlib import Path
import re
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def require(ok, why):
    if not ok:
        raise ValueError(why)


def run(cmd, work, status=0):
    result = subprocess.run(cmd, cwd=work, capture_output=True, timeout=120)
    require(result.returncode == status,
            f'{shlex.join(map(str, cmd))}: expected {status}, got {result.returncode}: '
            f'{result.stdout!r} {result.stderr!r}')
    return result


def refuse_mcg(mcg, work, file, diagnostic):
    result = subprocess.run([mcg, file], cwd=work, capture_output=True, timeout=120)
    require(result.returncode != 0 and diagnostic in result.stderr,
            f'{file}: expected refusal {diagnostic!r}, got '
            f'{result.returncode}: {result.stderr!r}')


def oracle_syntax(text):
    # Mechanical directive spelling only; instructions are emitted by mcg.
    sections = {'.text': '.text', '.rom': '.section .rodata',
                '.data': '.data', '.bss': '.bss'}
    data = {'1': 'byte', '2': 'short', '4': 'word', '8': 'quad'}
    text = re.sub(r'^\.sect (\S+)$', lambda m: sections[m[1]], text, flags=re.M)
    text = re.sub(r'^\.extern\b', '.globl', text, flags=re.M)
    text = re.sub(r'^([\t ]*)\.data([1248])\b', lambda m: m[1] + '.' + data[m[2]],
                  text, flags=re.M)
    return re.sub(r'^([\t ]*)\.align\b', r'\1.balign', text, flags=re.M)


def symbol(readelf, name, work):
    symbols = run([*readelf, '-Ws', name + '.elf'], work).stdout.decode()
    def find(target):
        matches = re.findall(rf'^\s*\d+:\s+([a-f0-9]+)\s+.*\s{target}$', symbols, re.M)
        require(len(matches) == 1, f'{name}: expected one {target} symbol')
        return int(matches[0], 16)
    return find('_w5_target'), find('_w5_slot')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', required=True, type=Path)
    parser.add_argument('--mcg', required=True, type=Path)
    parser.add_argument('--work', required=True, type=Path, help='new directory')
    parser.add_argument('--cc', default='clang --target=aarch64-linux-gnu')
    parser.add_argument('--ld', default='ld.lld')
    parser.add_argument('--readelf', default='llvm-readelf')
    parser.add_argument('--qemu', default='qemu-aarch64')
    args = parser.parse_args()
    staging, mcg, work = (p.resolve() for p in (args.staging, args.mcg, args.work))
    cc, ld, readelf, qemu = map(shlex.split, (args.cc, args.ld, args.readelf, args.qemu))
    work.mkdir(parents=True)
    run([staging / 'bin/ack', '-mem44', '-Vl8.8p8.8', '-c.k', HERE / 'probe.c',
         '-o', 'probe.k'], work)
    decoded = run([staging / 'lib/ack/em_decode', 'probe.k'], work).stdout.decode()
    (work / 'probe.em').write_text(decoded)
    for pattern in (r'mes 2,4,8', r'cal \$w5_relay', r'ret 8', r'lfr 8', r'loi 4'):
        require(re.search(pattern, decoded), f'ACK EM lacks {pattern}')
    print('PASS ACK C -> compact EM 4/8 (pointer argument, return and dereference)', flush=True)
    run([mcg, '-o', 'probe.ack.s', 'probe.k'], work)
    assembly = oracle_syntax((work / 'probe.ack.s').read_text())

    (work / 'indirect.c').write_text('int indirect(int (*f)(void)) { return f(); }\n')
    for options, name, diagnostic in (
            ([], 'narrow', b'this backend requires EM 4/8'),
            (['-Vl8.8p8.8'], 'wide-indirect', b'could not find any patterns to match')):
        run([staging / 'bin/ack', '-mem44', *options, '-c.k', 'indirect.c',
             '-o', name + '.k'], work)
        refuse_mcg(mcg, work, name + '.k', diagnostic)
    print('PASS wrong-model and indirect-call refusals', flush=True)

    # Narrow just the load through the address of the relocated slot. Leave
    # the relocation, argument packing, return and dereference untouched.
    control, count = re.subn(
        r'(add (x\d+), \2, :lo12:_w5_slot\n[\t ]*ldr )x(\d+)(, \[\2\])',
        r'\1w\3\4', assembly)
    require(count == 1, 'expected exactly one 64-bit load through _w5_slot')
    run([*cc, '-c', HERE / 'start.s', '-o', 'start.o'], work)
    for name, source, status in [('wide', assembly, 73), ('truncated', control, 91)]:
        (work / (name + '.s')).write_text(source)
        run([*cc, '-c', name + '.s', '-o', name + '.o'], work)
        relocs = run([*readelf, '-Wr', name + '.o'], work).stdout.decode()
        require(re.search(r'R_AARCH64_ABS64\s+\S+\s+_w5_target\s+\+\s+0\b', relocs),
                f'{name}: missing ABS64 relocation against _w5_target')
        run([*ld, '-m', 'aarch64elf', '-T', HERE / 'high.ld', 'start.o', name + '.o',
             '-o', name + '.elf'], work)
        target, slot = symbol(readelf, name, work)
        require(target == 0x100200000 and slot >= target,
                f'{name}: unexpected target {target:#x} or slot {slot:#x}')
        dump = run([*readelf, '-x', '.data', name + '.elf'], work).stdout.decode()
        raw = b''.join(bytes.fromhex(chunk) for line in dump.splitlines()
                       if line.strip().startswith('0x')
                       for chunk in line.split()[1:5] if re.fullmatch('[a-f0-9]{8}', chunk))
        require(raw[slot-target:slot-target+8] == target.to_bytes(8, 'little'),
                f'{name}: relocated pointer slot does not contain the high address')
        receipt = run([*qemu, name + '.elf'], work, status)
        require(not (receipt.stdout or receipt.stderr), f'{name}: unexpected QEMU output')
        print(f'PASS {name}: ABS64 {slot:#x} -> {target:#x}; QEMU exit {status}, empty output')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        sys.exit(f'FAIL: {exc}')
