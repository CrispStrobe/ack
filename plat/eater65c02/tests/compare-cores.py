#!/usr/bin/env python3
"""Compare ACK Eater ROMs on cw-board and Py65, including a warm reset."""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from importlib.metadata import version
from pathlib import Path

from py65_eater import Bus, check_reset

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNNER = HERE.parent / "tools/run-rom.mjs"
CRISPLIB = "c01a533da25b42ab70c35d2cbcabfff32e487dd2"
LIMIT_MS = 65_000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def board(path, root, limit=LIMIT_MS):
    return subprocess.run(["node", RUNNER, "--bw-board", root, "--reset-check",
                           "--max-ms", str(limit), path], capture_output=True, timeout=90)


def compare(path, root, expected):
    rom = path.read_bytes()
    require(len(rom) == 32768 and rom[0x7ffd] >= 128, f"{path}: invalid ROM")
    run = board(path, root)
    require(run.returncode == 0, f"{path}: {run.stderr!r} {run.stdout!r}")
    cold, warm = json.loads(run.stdout)
    require(cold == warm, f"{path}: cw-board changed after reset")
    require(cold["eot"] and bytes.fromhex(cold["serialHex"]) == expected + b"\x04",
            f"{path}: unexpected serial data {cold}")
    first = check_reset(rom, LIMIT_MS)
    # Instruction timing differs between the cores. Compare the machine
    # state and serial transcript, and keep both cycle counts.
    cycles = {"cwBoard": cold.pop("cycles"), "py65": first.pop("cycles")}
    require(first == cold, f"{path}: core disagreement {first} vs {cold}")
    return dict(romSha256=sha(rom), romBytes=len(rom), cycles=cycles, **cold)


def check_supplier(args, work, programs):
    revision = subprocess.check_output(["git", "-C", args.brickwright, "rev-parse", "HEAD"],
                                       text=True).strip()
    command = ["node", HERE / "code-supplier.mjs", args.brickwright, work]
    if args.package:
        command.extend(["--package", args.package, "--revision", args.revision])
    if args.chromium:
        command.extend(["--chromium", args.bw_board])
    raw = subprocess.check_output(command, timeout=600 if args.chromium else 120)
    report = json.loads(raw)
    report["brickwrightRevision"] = revision
    names = {"c42", "c48", "pascal42", "pascal48"}
    if args.chromium:
        names.add("cleanup")
        require(set(report["chromium"]["images"]) == names, "incomplete browser matrix")
        for name, boot in report["chromium"]["images"].items():
            for field in ("romSha256", "serialHex", "ramSha256"):
                require(boot[field] == programs[name][field], f"{name}: Chromium {field} differs")
            require(boot["cycles"] == programs[name]["cycles"]["cwBoard"],
                    f"{name}: browser cycles differ")
    require(set(report["images"]) == names, "incomplete Code matrix")
    for name, digest in report["images"].items():
        path = work / f"code-{name}.rom"
        image = path.read_bytes()
        require(sha(image) == digest, f"{name}: supplier ROM changed")
        if args.expect_old_startup and name in ("c42", "c48"):
            # Only the two immediate operands of LDA / LDX may differ.
            native = (work / f"{name}.rom").read_bytes()
            require(image[3:7] == bytes.fromhex("a906a200") and
                    image[:3] + bytes.fromhex("a900a206") + image[7:] == native,
                    f"{name}: unexpected supplier difference")
            result = board(path, args.bw_board)
            require(result.returncode == 1 and b"unmapped write at $45e8" in result.stderr,
                    f"{name}: old startup was not rejected by cw-board adapter")
            try:
                Bus(image).boot(1000)
            except ValueError as error:
                require(str(error) == "unmapped write at $45e8", str(error))
            else:
                raise ValueError(f"{name}: Py65 accepted the old startup")
        else:
            require(digest == programs[name]["romSha256"], f"{name}: supplier ROM differs")
    report["oldCStartupRejected"] = args.expect_old_startup
    return report


def replay(args, work):
    sdk = args.staging.resolve()
    system = sdk / "share/ack/eater65c02"
    fixtures = ROOT / "tests/targets/programs"
    programs = {}
    report = {
        "py65": version("py65"), "node": subprocess.check_output(["node", "-v"], text=True).strip(),
        "sdkSha256": {str(p.relative_to(sdk)): sha(p.read_bytes()) for p in
                      [sdk / "bin/ack", sdk / "bin/a65lod", system / "c-ansi.o",
                       system / "libsys.a", system / "libem.a", system / "libpascal.a",
                       system / "libbasic.a", system / "libc.a"]},
        "boardSha256": {p: sha((args.bw_board / "src" / p).read_bytes())
                        for p in ["m6502-machine.js", "w65c02.js", "w65c22.js"]},
        "ramFill": 0xa5, "bootsPerCore": 2, "programs": programs,
    }

    def build(name, source, expected, *flags):
        # Match the editor filenames embedded in Pascal images.
        entry = "main.pas" if source.suffix == ".p" else "main" + source.suffix
        folder = work / name
        folder.mkdir()
        (folder / entry).write_bytes(source.read_bytes())
        rom = work / f"{name}.rom"
        subprocess.run([sdk / "bin/ack", "-meater65c02", "-O1", *flags, "-o", rom, entry],
                       env=dict(os.environ, ACKDIR=str(sdk)), cwd=folder, check=True, timeout=60)
        programs[name] = dict(sourceSha256=sha(source.read_bytes()),
                              **compare(rom, args.bw_board, expected))
        print(f"{name}: both cores and resets passed", flush=True)

    for language, extension in [("c", "c"), ("pascal", "p"), ("basic", "bas")]:
        for number in ("42", "48"):
            source = fixtures / language / f"hello{number}.{extension}"
            build(language + number, source, source.with_suffix(".expect").read_bytes())
            if args.brickwright and language != "basic":
                (work / f"{language}{number}.{extension}").write_bytes(source.read_bytes())
        require(programs[language + "42"]["romSha256"] != programs[language + "48"]["romSha256"],
                f"{language}: edit did not change ROM")
    build("cleanup", HERE / "cleanup.c", b"cleanup ok\n")
    build("signal", HERE / "signal.c", b"signals unavailable\n")

    # A cycle budget exhausted before the first byte cannot be a successful run.
    path = work / "c42.rom"
    short = board(path, args.bw_board, 1)
    require(short.returncode == 1 and not json.loads(short.stdout)[0]["eot"]
            and not Bus(path.read_bytes()).boot(1)["eot"], "short run was accepted")
    report["stopBeforeEotMs"] = 1
    if args.brickwright:
        report["code"] = check_supplier(args, work, programs)
    if args.crisplib:
        report["crispLibRevision"] = CRISPLIB
        report["crcSources"] = {}
        for file in ("tests/ack/check.p", "pascal/core/crc16-type.p.inc", "pascal/core/crc16.p.inc"):
            data = subprocess.check_output(["git", "-C", args.crisplib, "show", CRISPLIB + ":" + file])
            report["crcSources"][file] = sha(data)
            (work / Path(file).name).write_bytes(data)
        build("crc", work / "check.p", b"CRC16 OK\n", "-DCRISP_PASCAL_ONLY", "-I" + str(work))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--bw-board", required=True, type=Path)
    parser.add_argument("--crisplib", type=Path, help="include the full Pascal CRC16 workload")
    parser.add_argument("--brickwright", type=Path, help="compare packaged Code C and Pascal ROMs")
    parser.add_argument("--package", type=Path, help="test an extracted compiler package before staging")
    parser.add_argument("--revision", help="expected full compiler revision for --package")
    parser.add_argument("--chromium", action="store_true", help="run Code edits on cw-board in Chromium")
    parser.add_argument("--expect-old-startup", action="store_true",
                        help="require both adapters to reject the historical Code C startup")
    parser.add_argument("--output", type=Path, default=Path(".obj/eater-cores.json"))
    args = parser.parse_args()
    if bool(args.package) != bool(args.revision):
        parser.error("supply --package and --revision together")
    if (args.expect_old_startup or args.package or args.chromium) and not args.brickwright:
        parser.error("Code checks require --brickwright")
    if args.expect_old_startup and args.chromium:
        parser.error("the browser check requires corrected C startup")
    with tempfile.TemporaryDirectory() as directory:
        report = replay(args, Path(directory))
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
