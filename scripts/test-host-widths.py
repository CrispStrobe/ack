#!/usr/bin/env python3
"""Measure the compiler host and check ACK I/O against fixed disk formats."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
# long, pointer bytes
MODELS = {"lp64": (8, 8), "llp64": (4, 8), "wasm32": (4, 4)}
OBJECT = ("rd", "rd_arhdr", "rd_bytes", "rd_int2", "rd_int4", "rd_ranlib",
          "wr", "wr_arhdr", "wr_bytes", "wr_int2", "wr_int4", "wr_ranlib")
RANGE_ERROR = "wide object exceeds 32-bit or host file offsets"


def expected_fields():
    """Object scalars are little-endian. Archive longs put the high word first."""
    labels = struct.pack("<4h", 0, 255, 256, 32767)
    offsets = struct.pack("<8i", -2**31, -65537, -32769, -1, 0, 32768, 65537, 2**31 - 1)
    ranlib = struct.pack("<4i", 0, 65537, 32768, 2**31 - 1)
    member = struct.pack("<14s2HBBH2H", b"a", 0x8000, 0, 0, 0, 0, 0x7fff, 0xffff)
    return labels + offsets + ranlib + member


def verify(model, measured, diagnostics):
    long, pointer = MODELS[model]
    expected = dict(bits_per_byte=8, int=4, long=long, pointer=pointer, arith=long,
                    offset=long, label=4, label_unsigned=1, lab_id=2, lab_id_signed=1,
                    ranlib=2 * pointer, outname=pointer + 8, bytes=expected_fields().hex())
    if measured != expected:
        raise ValueError(f"{model} mismatch: expected {expected}, got {measured}")
    # At 2 GiB, only long32 hosts have exhausted their seek range. Every
    # host must refuse a wide object beyond the format's 32-bit limit.
    errors = [RANGE_ERROR] * (2 if long == 4 else 1)
    if long == 4:
        errors += ["classic object exceeds host file offsets"] * 3
    errors.append(RANGE_ERROR)  # wide writer
    if long == 4:
        errors += ["symbol name offset exceeds LONG_MAX"] * 2
    if diagnostics != errors:
        raise ValueError(f"unexpected diagnostics: {diagnostics}")


def run(args, work, report):
    wasm = args.model == "wasm32"
    target = work / ("probe.js" if wasm else "probe.exe")
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra"]
    if args.sanitize:
        flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    if wasm:
        flags += ["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1"]
    report["compiler"] = subprocess.check_output([args.cc, "--version"], text=True).splitlines()[0]
    if "clang" in report["compiler"].lower() or wasm:
        flags.append("-Werror=shift-sign-overflow")
    subprocess.run([args.cc, *flags, "-I.", "-Ih", "-Imodules/h", "-Imodules/src/object",
                    "-include", "tests/host/seek-failure.h", "-include", "tests/host/writer-io.h",
                    "tests/host/widths.c", "tests/host/seek-failure.c",
                    *(f"modules/src/object/{name}.c" for name in OBJECT),
                    "-o", str(target)], cwd=ROOT, check=True, timeout=180)
    result = subprocess.run(["node", str(target)] if wasm else [str(target)], cwd=work,
                            capture_output=True, text=True, timeout=30)
    report.update(exit=result.returncode, diagnostics=result.stderr.splitlines())
    print(result.stderr, end="")
    result.check_returncode()
    report["measured"] = json.loads(result.stdout)
    verify(args.model, report["measured"], report["diagnostics"])
    raw = bytes.fromhex(report["measured"]["bytes"])
    report["sha256"] = hashlib.sha256(raw).hexdigest()
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS, required=True)
    parser.add_argument("--cc", required=True)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--output", type=Path, default=Path(".obj/host-widths.json"))
    args = parser.parse_args()
    report = dict(model=args.model, runner=platform.platform(), sanitized=args.sanitize, passed=False)
    try:
        with tempfile.TemporaryDirectory() as work:
            run(args, Path(work).resolve(), report)
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{args.model}: host widths, EGO arithmetic, {len(expected_fields())} field bytes and object I/O checks passed")
    print(f"SHA-256 {report['sha256']}")


if __name__ == "__main__":
    main()
