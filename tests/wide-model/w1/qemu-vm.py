#!/usr/bin/env python3
"""Run an ELF with Linux qemu-aarch64 inside an offline QEMU system guest."""
import argparse
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

INIT = b'''#!/busybox sh
/busybox mount -t proc proc /proc || /busybox poweroff -f
/qemu-aarch64 /program > /stdout 2> /stderr
status=$?
printf '__W1_STDOUT__\\n'
/busybox cat /stdout
printf '\\n__W1_STDERR__\\n'
/busybox cat /stderr
printf '\\n__W1_STATUS_%s__\\n' "$status"
/busybox poweroff -f
'''


def initramfs(path, busybox, qemu_user, program):
    with path.open('wb') as archive:
        def entry(name, mode=0, data=b'', major=0, minor=0):
            name = name.encode('ascii') + b'\0'
            fields = (0, mode, 0, 0, 1, 0, len(data), 0, 0, major, minor, len(name), 0)
            archive.write(b'070701' + ''.join(f'{v:08x}' for v in fields).encode())
            archive.write(name)
            archive.write(b'\0' * (-archive.tell() % 4))
            archive.write(data)
            archive.write(b'\0' * (-archive.tell() % 4))

        for name in ('dev', 'proc'):
            entry(name, stat.S_IFDIR | 0o755)
        entry('dev/console', stat.S_IFCHR | 0o600, major=5, minor=1)
        for name, data in [('init', INIT), ('busybox', busybox.read_bytes()),
                           ('qemu-aarch64', qemu_user.read_bytes()),
                           ('program', program.read_bytes())]:
            entry(name, stat.S_IFREG | 0o755, data)
        entry('TRAILER!!!')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kernel', type=Path, required=True, help='AArch64 Linux kernel')
    parser.add_argument('--busybox', type=Path, required=True, help='static Linux AArch64 BusyBox')
    parser.add_argument('--qemu-user', type=Path, required=True, help='static Linux qemu-aarch64')
    parser.add_argument('--system', default='qemu-system-aarch64')
    parser.add_argument('program', type=Path)
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix='w1-qemu-') as tmp:
            image = Path(tmp) / 'initramfs.cpio'
            initramfs(image, args.busybox, args.qemu_user, args.program)
            vm = subprocess.run([
                args.system, '-machine', 'virt', '-cpu', 'cortex-a57', '-m', '256M',
                '-display', 'none', '-monitor', 'none', '-serial', 'stdio', '-nic', 'none',
                '-no-reboot', '-kernel', args.kernel, '-initrd', image,
                '-append', 'console=ttyAMA0 quiet panic=1 rdinit=/init',
            ], capture_output=True, timeout=90)
        console = vm.stdout.replace(b'\r\n', b'\n')
        result = re.search(rb'^__W1_STDOUT__\n(.*?)\n__W1_STDERR__\n(.*?)\n'
                           rb'__W1_STATUS_(\d+)__\n', console, re.M | re.S)
        if vm.returncode or not result:
            sys.stderr.buffer.write(vm.stdout + vm.stderr)
            print(f'guest execution receipt missing (VM exit {vm.returncode})', file=sys.stderr)
            return 1
        sys.stdout.buffer.write(result[1])
        sys.stderr.buffer.write(result[2])
        return int(result[3])
    except subprocess.TimeoutExpired as exc:
        sys.stderr.buffer.write((exc.stdout or b'') + (exc.stderr or b''))
        print('guest timed out', file=sys.stderr)
    except OSError as exc:
        print(exc, file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
