#!/usr/bin/env python3
"""Compare the ACK STM32F4 startup fixture in QEMU and Renode."""

import argparse
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile

HARNESS = runpy.run_path(str(Path(__file__).with_name("run-tests.py")))
BOARD = "stm32f4"
STATUS = 42
EXIT = (
    rb"cpu\.semihosting: Program exited with reason ADP_Stopped_ApplicationExit\(0x20026\)"
    rb" and return code (-?\d+)\r?$"
)


def run_renode(renode, image, flash, initial_ram):
    work = image.parent
    (work / "semihost.repl").write_text(
        "semihosting: CPU.SemihostingHandler @ cpu\n"
        "console: UART.SemihostingUart @ semihosting .InputOutputError\n"
    )
    script = work / "startup.resc"
    script.write_text("\n".join([
        "mach create",
        "machine LoadPlatformDescription @platforms/boards/stm32f4_discovery.repl",
        "machine LoadPlatformDescription $ORIGIN/semihost.repl",
        f"sysbus LoadBinary $ORIGIN/{image.name} {flash:#x}",
        f"cpu VectorTableOffset {flash:#x}",
        *(f"sysbus WriteDoubleWord {address:#x} 0x5a5a5a5a" for address in initial_ram),
        "cpu.semihosting.console CreateFileBackend $ORIGIN/console.txt",
        'emulation RunFor "0.01"',
        "quit",
    ]) + "\n")
    try:
        log = HARNESS["checked_run"](
            [renode, "--disable-gui", "--port", "-1", "--plain", "--hide-analyzers",
             "--config", work / "renode.config", "--execute", f"include @{script.name}"],
            cwd=work, stdin=subprocess.DEVNULL, timeout=120
        )
    except subprocess.TimeoutExpired as error:
        log = (error.stdout or b"").decode(errors="replace")
        raise RuntimeError(f"Renode did not finish within {error.timeout} seconds\n{log}") from error
    # Renode logs the guest status. Its process status reports the monitor's result.
    guest_statuses = [int(value) for value in re.findall(EXIT, log, re.MULTILINE)]
    if guest_statuses != [STATUS]:
        raise RuntimeError(f"Renode guest exit statuses {guest_statuses}, expected [{STATUS}]\n"
                           + log.decode(errors="replace"))
    console = (work / "console.txt").read_bytes().replace(b"\r\n", b"\n")
    if console != HARNESS["STARTUP_OUTPUT"]:
        raise RuntimeError(f"Renode console {console!r}, expected {HARNESS['STARTUP_OUTPUT']!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path,
                        default=os.environ.get("ACKMATRIX_STAGING", ".obj/staging"))
    parser.add_argument("--renode", default=os.environ.get("RENODE"))
    args = parser.parse_args()
    renode = shutil.which(args.renode or "renode")
    qemu = shutil.which("qemu-system-arm")
    stage = args.staging.resolve()
    if args.renode and not renode:
        print(f"FAIL Renode executable is unavailable: {args.renode}")
        return 1
    platform = stage / "share/ack" / BOARD
    if not renode or not qemu or not (platform / "libc.a").is_file():
        print(f"SKIP {BOARD}: requires Renode, qemu-system-arm and the staged STM32F4 SDK")
        return 77
    machine, flash, _ = HARNESS["BOARDS"][BOARD]
    try:
        with tempfile.TemporaryDirectory(prefix="ack-renode-") as directory:
            image, initial_ram = HARNESS["compile_startup"](stage, BOARD, Path(directory))
            HARNESS["boot"](qemu, machine, image, STATUS, HARNESS["STARTUP_OUTPUT"], initial_ram)
            run_renode(renode, image, flash, initial_ram)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"FAIL {BOARD}: {error}")
        return 1
    print(f"PASS {BOARD}: QEMU and Renode agree on startup, console and guest exit status {STATUS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
