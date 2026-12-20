"""Common regression tests for the Cortex-M semihosting platforms."""

import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BOARDS = {
    "microbit1": ("microbit", 0x00000000, 0x20004000),
    "stm32f1": ("stm32vldiscovery", 0x08000000, 0x20002000),
    "stm32f4": ("netduinoplus2", 0x08000000, 0x20020000),
}
RAM_BASE = 0x20000000
VECTOR_TABLE_SIZE = 16 * 4

STARTUP_FIXTURE = r"""#include <stdio.h>
int data_val = 42;
int bss_val;
int main(void)
{
	int i, sum = 0;
	for (i = 0; i < 3; i++)
		sum += i;
	printf("int %d hex %x\n", 42, 0xbeef);
	printf("sum %d data %d bss %d\n", sum, data_val, bss_val);
	return 42;
}
"""


def validate_vectors(image, flash, stack_top):
    if len(image) <= VECTOR_TABLE_SIZE:
        raise ValueError(f"image is only {len(image)} bytes")
    stack, *handlers = struct.unpack_from("<16I", image)
    if stack != stack_top:
        raise ValueError(f"initial SP {stack:#010x}, expected {stack_top:#010x}")
    for index, handler in enumerate(handlers, start=1):
        address = handler & ~1
        if not (handler & 1 and flash + VECTOR_TABLE_SIZE <= address < flash + len(image) - 1):
            raise ValueError(f"vector {index} has invalid handler {handler:#010x}")


def checked_run(args, **options):
    result = subprocess.run(
        args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60, **options
    )
    if result.returncode:
        raise RuntimeError(f"{Path(args[0]).name} exited with {result.returncode}: {result.stdout!r}")
    return result.stdout


def boot(qemu, machine, image, status, output=b"", initial_ram=()):
    args = [
        qemu, "-M", machine, "-display", "none", "-monitor", "none", "-serial", "none",
        "-semihosting-config", "enable=on,target=native", "-kernel", image,
    ]
    for address in initial_ram:
        args += ["-device", f"loader,addr={address:#x},data=0x5a5a5a5a,data-len=4"]
    result = subprocess.run(
        args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60
    )
    got = result.stdout.replace(b"\r\n", b"\n")
    if result.returncode != status or got != output:
        raise RuntimeError(f"QEMU exit/output {(result.returncode, got)!r}, expected {(status, output)!r}")


def main(board):
    repo = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT).resolve()
    obj = Path(os.environ.get("ACKMATRIX_OBJ") or repo / ".obj/nat")
    if not obj.is_dir():
        obj = repo / ".obj"
    stage = Path(os.environ.get("ACKMATRIX_STAGING") or obj / "staging").resolve()
    ack = stage / "bin/ack"
    platform = stage / "share/ack" / board
    missing = [file for file in (ack, platform / "boot.o", platform / "libc.a")
               if not file.is_file()]
    if missing:
        print(f"SKIP {board}: missing built platform files: {', '.join(map(str, missing))}")
        return 77
    qemu = shutil.which("qemu-system-arm")
    if qemu is None:
        print(f"SKIP {board}: qemu-system-arm not installed")
        return 77

    machine, flash, stack_top = BOARDS[board]
    env = dict(os.environ, ACKDIR=str(stage))
    try:
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)

            def compile_image(name, source, *extra):
                src = tmp / f"{name}.c"
                src.write_text(source)
                image = tmp / f"{name}.bin"
                checked_run([ack, f"-m{board}", "-o", image, src, *extra], cwd=tmp, env=env)
                return image

            image = compile_image("c42", "int main(void) { return 42; }\n")
            validate_vectors(image.read_bytes(), flash, stack_top)
            print("PASS vectors      stack pointer and Thumb handlers in the flash image")
            boot(qemu, machine, image, 42)
            print("PASS c42          exit status 42")

            image = compile_image("c48", "int f(int a, int b) { return a * b; }\n"
                                  "int main(void) { return f(6, 8); }\n")
            boot(qemu, machine, image, 48)
            print("PASS c48          exit status 48")

            leaf = tmp / "leaf.s"
            leaf.write_text(".sect .text\n.define _leaf\n.thumb_func\n_leaf:\n\tbx lr\n")
            image = compile_image("leaf-call", "extern void write0(const char *);\n"
                                  "extern void leaf(void);\n"
                                  "int main(void) { leaf(); write0(\"leaf returned\\n\"); return 42; }\n", leaf)
            boot(qemu, machine, image, 42, b"leaf returned\n")
            print("PASS leaf         two-byte assembly object preserves later literal pools")

            trap = tmp / "trap.s"
            trap.write_text(".sect .text\n.define _trigger_fault\n.thumb_func\n"
                            "_trigger_fault:\n\t.data2 0xde00\n")
            image = compile_image("fault", "void trigger_fault(void);\n"
                                  "int main(void) { trigger_fault(); return 42; }\n", trap)
            boot(qemu, machine, image, 3)
            print("PASS fault        undefined Thumb instruction reaches the fault handler")

            src = tmp / "startup.c"
            src.write_text(STARTUP_FIXTURE)
            linked = tmp / "startup.out"
            image = tmp / "startup.bin"
            checked_run([ack, f"-m{board}", "-c.out", "-o", linked, src], cwd=tmp, env=env)
            symbols = checked_run([stage / "bin/anm", "-g", linked]).decode().splitlines()
            addresses = {fields[-1]: int(fields[0], 16)
                         for line in symbols if (fields := line.split())
                         and fields[-1] in ("_data_val", "_bss_val")}
            initial_ram = [addresses["_data_val"], addresses["_bss_val"]]
            if len(set(initial_ram)) != 2 or any(
                n % 4 or not RAM_BASE <= n <= stack_top - 4 for n in initial_ram
            ):
                raise ValueError(f"unexpected data/BSS addresses: {addresses!r}")
            checked_run([stage / "bin/aout2bin", "-b", hex(flash), "-r", linked, image])
            boot(qemu, machine, image, 42, b"int 42 hex beef\nsum 3 data 42 bss 0\n", initial_ram)
            print("PASS startup      data copy and BSS clear over nonzero RAM, exact console output")
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"FAIL {board}: {error}")
        return 1
    return 0
