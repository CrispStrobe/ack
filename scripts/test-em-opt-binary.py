#!/usr/bin/env python3
"""Check that both optimizer output routes preserve compact EM binary bytes.

Library mode (-L) adds one export message to the ordinary optimized stream.
Everything after that message must remain byte-identical, including NUL, LF,
CR, SUB (0x1a), CRLF and 0xff inside a string. Decode and re-encode both
streams to validate their structure independently of the byte comparison.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from brickwright_provenance import BUILD_PRODUCTS, sha256, source_metadata


ROOT = Path(__file__).resolve().parents[1]
SOURCE = r''' mes 2,2,2
 exa payload
payload
 con "ACK\000\012\015\032\015\012\377END"
 exp $probe
 pro $probe,0
 loc 42
 ret 2
 end 0
'''
PAYLOAD = b"ACK\x00\x0a\x0d\x1a\x0d\x0a\xffEND\x00"
# The compact format is defined in h/em_table: magic, then mes ms_emx,2,2.
HEADER = bytes((173, 0, 159, 122, 122, 122, 255))
DATA_SYMBOL = bytes((244, 127)) + b"payload"
PROC_SYMBOL = bytes((249, 125)) + b"probe"
EXPORTS = tuple(bytes((159, 128)) + first + second + bytes((255,))
                for first, second in ((DATA_SYMBOL, PROC_SYMBOL), (PROC_SYMBOL, DATA_SYMBOL)))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def executable(path):
    path = path.resolve()
    if not path.is_file() and path.with_suffix(".exe").is_file():
        path = path.with_suffix(".exe")
    require(path.is_file(), "required tool is missing: " + str(path))
    return path


def without_exports(data):
    require(data.startswith(HEADER), "optimizer output has an invalid compact EM header")
    for message in EXPORTS:
        if data[len(HEADER):].startswith(message):
            return data[:len(HEADER)] + data[len(HEADER) + len(message):]
    raise RuntimeError("library output omitted the expected payload/probe export message")


def compare_outputs(plain, library):
    require(plain.startswith(HEADER), "ordinary output has an invalid compact EM header")
    require(plain.count(PAYLOAD) == 1, "ordinary output changed binary payload bytes")
    require(library.count(PAYLOAD) == 1, "library output changed binary payload bytes")
    require(without_exports(library) == plain,
            "library output differs from ordinary output after removing its export message")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True, help="staged ACK prefix")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/em-opt-binary")
    parser.add_argument("--optimizer", type=Path, action="append",
                        help="test an explicit optimizer instead of the staged em_opt and em_opt2")
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()
    if not 0 < args.timeout <= 300:
        parser.error("--timeout must be positive and no greater than 300 seconds")
    staging, output = args.staging.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    (output / "tmp").mkdir(exist_ok=True)
    environment = dict(os.environ, TMPDIR=str(output / "tmp"), TMP=str(output / "tmp"))
    encoder = executable(staging / "lib/ack/em_encode")
    decoder = executable(staging / "lib/ack/em_decode")
    optimizers = [executable(path) for path in (args.optimizer or
                  [staging / "lib/ack/em_opt", staging / "lib/ack/em_opt2"])]
    tool_hashes = {str(path): sha256(path) for path in [encoder, decoder, *optimizers]}
    source = source_metadata(ROOT, excluded_paths=BUILD_PRODUCTS + ("bdos.img",))
    report = {"schemaVersion": 1, "status": "running",
              "sourceCheckout": {key: value for key, value in source.items() if key != "files"},
              "tools": tool_hashes, "fixtureSha256": hashlib.sha256(SOURCE.encode()).hexdigest(),
              "payloadHex": PAYLOAD.hex(), "cells": [], "negativeControls": [], "commands": []}
    report_path = output / "qualification.json"
    report_path.unlink(missing_ok=True)

    def run(argv, input_bytes=None, expected_success=True):
        completed = subprocess.run([str(part) for part in argv], input=input_bytes,
                                   capture_output=True, cwd=output, env=environment, timeout=args.timeout)
        record = {"command": [str(part) for part in argv], "exitCode": completed.returncode,
                  "stdinBytes": len(input_bytes) if input_bytes is not None else None,
                  "stdoutBytes": len(completed.stdout),
                  "stdoutSha256": hashlib.sha256(completed.stdout).hexdigest(),
                  "stderr": completed.stderr.decode("utf-8", "replace")}
        report["commands"].append(record)
        if expected_success:
            require(completed.returncode == 0, "tool failed: " + json.dumps(record))
        return completed

    def artifact(path):
        return {"path": path.relative_to(output).as_posix(), "bytes": path.stat().st_size,
                "sha256": sha256(path)}

    try:
        (output / "input.e").write_bytes(SOURCE.encode())
        encoded = output / "input.k"
        encoded.unlink(missing_ok=True)
        run([encoder, "input.e", "input.k"])
        compact = encoded.read_bytes()
        require(compact.count(PAYLOAD) == 1, "encoder did not emit the required binary fixture")
        report["encodedFixture"] = artifact(encoded)
        for index, optimizer in enumerate(optimizers):
            for input_mode in ("filename", "stdin"):
                label = str(index) + "-" + optimizer.stem + "-" + input_mode
                outputs = {}
                for library in (False, True):
                    mode = "library" if library else "ordinary"
                    path = output / (label + "-" + mode + ".m")
                    argv = [optimizer, *(["-L"] if library else []),
                            *([encoded] if input_mode == "filename" else [])]
                    result = run(argv, compact if input_mode == "stdin" else None)
                    path.write_bytes(result.stdout)
                    outputs[mode] = path
                plain = outputs["ordinary"].read_bytes()
                library = outputs["library"].read_bytes()
                compare_outputs(plain, library)
                for mode, path in outputs.items():
                    readable = path.with_suffix(".e")
                    readable.unlink(missing_ok=True)
                    run([decoder, path, readable])
                    roundtrip = path.with_suffix(".roundtrip.k")
                    roundtrip.unlink(missing_ok=True)
                    run([encoder, readable, roundtrip])
                    require(roundtrip.read_bytes() == path.read_bytes(),
                            "decoder/encoder round trip changed compact output: " + label + "/" + mode)
                report["cells"].append({"optimizer": str(optimizer), "inputMode": input_mode,
                                        "status": "passed", "ordinary": artifact(outputs["ordinary"]),
                                        "library": artifact(outputs["library"]),
                                        "byteIdentityExceptExportMessage": True,
                                        "decoderEncoderRoundtrip": True})
                print("PASS:", optimizer.name, input_mode, "ordinary/-L binary bytes and decode round trips", flush=True)

        # Show that the oracle rejects the Windows text-mode transformation
        # and a text-mode reader's SUB-as-EOF behavior, not merely valid syntax.
        for label, corrupted in (("lf-to-crlf", library.replace(b"\x0a", b"\x0d\x0a")),
                                 ("sub-as-eof", library.split(b"\x1a", 1)[0])):
            require(corrupted != library, "negative control did not alter the compact stream")
            try:
                compare_outputs(plain, corrupted)
            except RuntimeError as error:
                reason = str(error)
            else:
                raise RuntimeError("binary output oracle accepted " + label)
            path = output / ("negative-" + label + ".m")
            path.write_bytes(corrupted)
            readable = path.with_suffix(".e")
            readable.unlink(missing_ok=True)
            decoded = run([decoder, path, readable], expected_success=False)
            # Corrupt bytes can still form syntactically valid instructions.
            # The byte oracle must reject them even if the decoder succeeds.
            reencoded = None
            if decoded.returncode == 0:
                roundtrip = path.with_suffix(".roundtrip.k")
                roundtrip.unlink(missing_ok=True)
                reencoded = run([encoder, readable, roundtrip], expected_success=False)
                if reencoded.returncode == 0:
                    require(roundtrip.read_bytes() != library,
                            "negative control unexpectedly decodes to the valid library stream")
            report["negativeControls"].append({"name": label, "status": "rejected-as-required",
                                               "failure": reason, "artifact": artifact(path),
                                               "decoderExitCode": decoded.returncode,
                                               "reencoderExitCode": (reencoded.returncode
                                                                     if reencoded is not None else None)})
        require(all(sha256(Path(path)) == digest for path, digest in tool_hashes.items()),
                "optimizer/codec tool bytes changed during qualification")
        final_source = source_metadata(ROOT, excluded_paths=BUILD_PRODUCTS + ("bdos.img",))
        require((source["revision"], source["sha256"]) == (final_source["revision"], final_source["sha256"]),
                "source checkout changed during qualification")
        for cell in report["cells"]:
            for mode in ("ordinary", "library"):
                path = output / cell[mode]["path"]
                require(artifact(path) == cell[mode], "retained compact output changed during qualification")
        require(artifact(encoded) == report["encodedFixture"], "encoded fixture changed during qualification")
        report["status"] = "passed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = str(error)
        raise
    finally:
        report_path.write_text(json.dumps(report, indent=2) + "\n")
    print("Optimizer binary-output qualification:", report_path)


if __name__ == "__main__":
    main()
