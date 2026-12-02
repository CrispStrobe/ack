#!/usr/bin/env python3
"""Verify retained Occam runtime observations without rerunning the compiler.

Expected outputs, diagnostics and fixture membership below are independent of
the receipt writer. Hash equality alone cannot qualify a diagnostic or file.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


OUTPUTS = {
    "hello": ("tests/occam/hello.ocm", b"ACK\n"),
    "byte-width": ("tests/occam/byte-width.ocm", b"BYTE\n"),
    "use_prnt": ("lang/occam/test/use_prnt.ocm", b"philosopher 2048 eats ice\n"
                 b"phil.                65536 also\n10 times 10 makes 100\n"),
    "copy": ("lang/occam/test/copy.ocm", b"Occam channels\n\x00\xff"),
    "integers": ("tests/occam/integers.ocm", b"65536\n-70000\n2147483647\n-2147483648\n"),
    "channels": ("tests/occam/channels.ocm", b"100000\nABCD\n"),
    "arrays": ("tests/occam/arrays.ocm", b"separate strings\nadjacent strings\nabcd\nc\n"),
    "files": ("tests/occam/files.ocm", b"A\n"),
    "matmul": ("lang/occam/test/matmul.ocm", b"n?\nA?\nx?\nk?\ny[0]=   24\ny[1]=   47\n"),
    "xxtoy": ("lang/occam/test/xxtoy.ocm", b"fX\n"),
    "terminal": ("tests/occam/terminal.ocm", b"Q\r\n"),
    "alt-input-nonblock-False": ("tests/occam/alt-input.ocm", b"ready\n"),
    "alt-input-nonblock-True": ("tests/occam/alt-input.ocm", b"ready\n"),
}
REJECTIONS = {
    "syntax": (b"output ! (\n", b"syntax error"),
    "remainder-zero": (b"output ! (3\\0)\n", b"division by zero"),
    "shift-range": (b"output ! (1 << 32)\n", b"shift count"),
    "long-string": (b'output ! "' + b"x" * 256 + b'"\n', b"exceeds 255"),
    "combined-string": (b'output ! "' + b"x" * 200 + b'" "' + b"y" * 100 + b'"\n',
                        b"combined string literal"),
    "large-array": (b"var oversized[#7fffffff]:\nskip\n", b"local storage exceeds"),
    "unsupported-port": (b"PORT\n", b"syntax error"),
}
TRAPS = {"bounds": b"array bound error", "deadlock": b"DEADLOCK"}
TARGETS = {"linux386", "linux68k", "linuxmips", "linuxppc", "em22", "em24", "em44", "emvm"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def retained_file(directory, name):
    require(isinstance(name, str) and name != "", "missing retained path")
    relative = Path(name)
    require(not relative.is_absolute() and ".." not in relative.parts,
            f"unsafe retained path: {name}")
    path = directory / relative
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(directory),
            f"missing or unsafe retained file: {name}")
    return path.read_bytes()


def stream(observation, key):
    value = observation.get(key + "_hex")
    require(isinstance(value, str) and re.fullmatch(r"(?:[0-9a-f]{2})*", value) is not None,
            f"missing or malformed {key} bytes")
    return bytes.fromhex(value)


def process(observation):
    require(isinstance(observation, dict), "missing process observation")
    command = observation.get("command")
    require(isinstance(command, list) and len(command) >= 2
            and all(isinstance(arg, str) and arg for arg in command), "missing process command")
    require(type(observation.get("returncode")) is int, "missing process return code")
    return command, observation["returncode"], stream(observation, "stdout"), stream(observation, "stderr")


def verify_receipt(directory, *, source_root=None, receipt=None):
    """Return checked counts; raise on omitted, stale, or contradictory evidence.

    source_root optionally binds copied fixture bytes and the source inventory
    to the caller's reviewed checkout. Without it this is a retained-byte audit,
    not independent confirmation that the named Git revision produced the run.
    """
    directory = Path(directory).resolve()
    if receipt is None:
        receipt = json.loads((directory / "qualification.json").read_text())
    require(receipt.get("retained_evidence_version") == 1, "missing retained evidence version")
    target = receipt.get("target")
    require(target in TARGETS, "unknown Occam target")
    # These are original process locations, not paths to reopen on replay.
    # Retained files may move; observed argv strings must remain consistent.
    for field in ("compiler_path", "emulator_path", "source_root", "output_root"):
        value = receipt.get(field)
        require(isinstance(value, str) and Path(value).is_absolute()
                and ".." not in Path(value).parts and str(Path(value)) == value,
                f"missing or malformed original location: {field}")
    original_source = Path(receipt["source_root"])
    original_output = Path(receipt["output_root"])
    outputs = dict(OUTPUTS)
    if target == "emvm":
        outputs["clock"] = ("tests/occam/clock.ocm", b"CLOCK\n")
    expected = {(name, opt, "execution") for name in outputs for opt in (0, 1)}
    expected |= {(name, opt, "runtime-rejection") for name in TRAPS for opt in (0, 1)}
    expected |= {(name, opt, "compile-rejection") for name in REJECTIONS for opt in (0, 1)}
    extra_kind = {"linux68k": ("range-abi", "range-check-abi", "tests/occam/range-abi.e"),
                  "linuxppc": ("narrow-store", "narrow-store", "tests/ppc/narrow-store.e")}.get(target)
    if extra_kind:
        expected |= {(f"{extra_kind[0]}-negative-{negative}", opt, extra_kind[1])
                     for negative in (0, 1) for opt in (0, 1)}
    rows = receipt.get("results")
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows), "missing result rows")
    keys = [(row.get("case"), row.get("optimization"), row.get("kind")) for row in rows]
    require(len(keys) == len(set(keys)) and set(keys) == expected, "wrong or duplicate fixture membership")
    # ALT blocking/nonblocking rows deliberately share one compilation.
    counts = {"rows": len(rows), "compile_observations": 0, "executions": 0, "files": 0}
    for row in rows:
        name, opt, kind = row["case"], row["optimization"], row["kind"]
        require(type(opt) is int, "optimization must be an integer")
        label = f"{name}/O{opt}"
        compile_name = "alt-input" if name.startswith("alt-input-") else name
        expected_binary = f"{compile_name}-O{opt}.exe"
        source = retained_file(directory, row.get("source_file"))
        require(digest(source) == row.get("source_sha256"), f"{label}: source hash differs")
        command, code, stdout, stderr = process(row.get("compile"))
        require(command[0] == receipt["compiler_path"] and Path(command[0]).name == "ack"
                and command[1:3] == ["-m" + target, f"-O{opt}"],
                f"{label}: wrong compiler command")
        require(len(command) >= 6 and command[-3] == "-o", f"{label}: missing compiler output argument")
        require(command[-2] == str(original_output / expected_binary),
                f"{label}: compiler output does not match fixture")
        if kind in ("execution", "runtime-rejection", "compile-rejection"):
            require(len(command) == 6, f"{label}: unexpected compiler flags")
        counts["compile_observations"] += 1
        if kind == "compile-rejection":
            source_expected, diagnostic = REJECTIONS[name]
            require(command[-1] == str(original_output / f"reject-{name}.ocm"),
                    f"{label}: wrong rejection compiler source")
            require(source == source_expected, f"{label}: rejection source differs")
            require(0 < code < 128 and row.get("returncode") == code and diagnostic in stderr,
                    f"{label}: missing actual compiler diagnostic or wrong exit")
            require(row.get("diagnostic") == diagnostic.decode(), f"{label}: wrong diagnostic label")
            continue
        require(code == 0, f"{label}: compilation did not succeed")
        if "compile_stderr" in row:
            require(row["compile_stderr"].encode() == stderr, f"{label}: legacy compiler stderr differs")
        binary_name = row.get("binary")
        require(binary_name == expected_binary, f"{label}: binary does not match fixture")
        binary = retained_file(directory, binary_name)
        require(len(binary) == row.get("binary_bytes") and digest(binary) == row.get("binary_sha256"),
                f"{label}: binary size/hash differs")
        runtime_command, code, stdout, stderr = process(row)
        require(runtime_command == [receipt["emulator_path"], command[-2]],
                f"{label}: execution command does not match runner and compiler output")
        counts["executions"] += 1
        if kind == "runtime-rejection":
            source_path = f"tests/occam/{name}.ocm"
            require(code in (-6, 134) and TRAPS[name] in stderr,
                    f"{label}: missing actual runtime diagnostic or wrong exit")
            require(row.get("diagnostic") == TRAPS[name].decode(), f"{label}: wrong diagnostic label")
        elif kind == "execution":
            source_path, expected_output = outputs[name]
            require(code == 0 and stdout == expected_output and not stderr,
                    f"{label}: wrong execution output/exit")
            if name.startswith("alt-input-"):
                require(row.get("descriptor_flags_preserved") is True, f"{label}: descriptor observation missing")
            elif name == "terminal":
                require(row.get("raw_and_text_verified") is True, f"{label}: terminal observation missing")
            elif name == "files":
                file = row.get("file_output", {})
                require(file.get("path") == f"files-O{opt}.roundtrip.bin", f"{label}: missing distinct file artifact")
                contents = retained_file(directory, file["path"])
                require(contents == b"\x00\xffA\n", f"{label}: wrong actual file roundtrip bytes")
                require(file.get("bytes") == 4 and file.get("sha256") == digest(contents),
                        f"{label}: file size/hash differs")
                counts["files"] += 1
        else:
            source_path = extra_kind[2]
            negative = name.endswith("-1")
            require(code == (71 if negative else 0) and not stdout and not stderr,
                    f"{label}: wrong ABI control output/exit")
            require(row.get("negative_control") is negative and row.get("expected_returncode") == code,
                    f"{label}: wrong ABI control label")
            require(command[3:-3] == ["-.c", "-DWRONG_EXPECTATION=" + str(int(negative))],
                    f"{label}: wrong ABI control compiler defines")
        require(row.get("source") == source_path, f"{label}: wrong source path")
        require(command[-1] == str(original_source / source_path), f"{label}: wrong compiler source")
        if source_root is not None:
            require(source == retained_file(Path(source_root).resolve(), source_path),
                    f"{label}: source differs from reviewed checkout")
        if target in ("em22", "em24", "em44"):
            log = retained_file(directory, row.get("interpreter_log"))
            require(digest(log) == row.get("interpreter_log_sha256"), f"{label}: interpreter log hash differs")
            warnings = [int(x) for x in re.findall(rb"^\(Warning (\d+),", log, re.M)]
            require(warnings == row.get("interpreter_warnings"), f"{label}: interpreter warnings differ")
            if kind != "runtime-rejection":
                require(all(w in {5, 43, 64, 71, 72, 93, 94} for w in warnings),
                        f"{label}: unexpected interpreter warning")
    if source_root is not None:
        inventory = receipt.get("source_sha256")
        require(isinstance(inventory, dict) and inventory, "missing source inventory")
        for path, expected_hash in inventory.items():
            require(digest(retained_file(Path(source_root).resolve(), path)) == expected_hash,
                    f"source inventory differs: {path}")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="directory containing qualification.json")
    parser.add_argument("--source-root", type=Path, help="optionally compare against the reviewed source checkout")
    args = parser.parse_args()
    print(json.dumps({"status": "passed", **verify_receipt(args.output, source_root=args.source_root)}))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, KeyError, TypeError) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
