#!/usr/bin/env python3
"""Check that Pascal file records follow the target ABI, not the compiler host.

Run against the freshly built native em_pc frontend.  This focused regression
checks its default file buffer contract for every data model in the advertised
WASM targets; the complete WASM matrix separately checks native/hosted bytes.
All inputs, EM outputs, command logs and the JSON receipt remain under --output.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


MODELS = {
    "22": "-Vw2.2i2.2l4.2p2.2f8.2S2.2",
    "24": "-Vw2.2i2.2l4.2p4.2f8.2S2.2",
    "44": "-Vw4.4i4.4l4.4p4.4f8.4S4.4",
}
FIXTURES = {
    "text": "program layout(output); begin writeln('Pascal layout ok') end.\n",
    "typed": (
        "program layout(output);\n"
        "type large = array[1..2048] of char;\n"
        "var f: file of large; t: text;\n"
        "begin writeln('Pascal typed layout ok') end.\n"
    ),
}
INVALID_FLAGS = ("-B0", "-B-1", "-B", "-Bjunk", "-B64x")


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def save_report(output, report):
    temporary = output / "qualification.json.tmp"
    temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output / "qualification.json")


def run_frontend(frontend, output, directory, source, model, name, flags, timeout):
    destination = directory / (name + ".k")
    # A previous invocation must never satisfy the current output assertion.
    destination.unlink(missing_ok=True)
    command = [str(frontend), model, *flags, str(source), str(destination)]
    started = time.monotonic()
    timed_out = False
    try:
        process = subprocess.run(command, capture_output=True, timeout=timeout)
        stdout, stderr, exit_code = process.stdout, process.stderr, process.returncode
    except subprocess.TimeoutExpired as exc:
        stdout, stderr, exit_code = exc.stdout or b"", exc.stderr or b"", None
        timed_out = True
    stdout_path = directory / (name + ".stdout.log")
    stderr_path = directory / (name + ".stderr.log")
    stdout_path.write_bytes(stdout)
    stderr_path.write_bytes(stderr)
    result = {
        "command": command,
        "exitCode": exit_code,
        "timedOut": timed_out,
        "durationMs": round((time.monotonic() - started) * 1000, 3),
        "stdout": str(stdout_path.relative_to(output)),
        "stderr": str(stderr_path.relative_to(output)),
    }
    if destination.is_file():
        result["artifact"] = {
            "path": str(destination.relative_to(output)),
            **identity(destination),
        }
    return result


def compiled(result):
    return (
        result["exitCode"] == 0
        and not result["timedOut"]
        and result.get("artifact", {}).get("bytes", 0) > 0
    )


def qualify(args, output, report):
    frontend = Path(args.frontend).resolve(strict=True)
    if not frontend.is_file() or not os.access(frontend, os.X_OK):
        raise ValueError("--frontend must name an executable em_pc file")
    original_identity = identity(frontend)
    report["frontend"] = {"path": str(frontend), **original_identity}
    report["harness"] = {"path": str(Path(__file__).resolve()), **identity(Path(__file__))}
    report["models"] = MODELS
    report["timeoutSeconds"] = args.timeout
    save_report(output, report)

    for model_name, model in MODELS.items():
        for fixture_name, fixture in FIXTURES.items():
            directory = output / (model_name + "-" + fixture_name)
            directory.mkdir(parents=True, exist_ok=True)
            source = directory / "input.p"
            source.write_text(fixture, encoding="ascii")
            case = {
                "model": model_name,
                "fixture": fixture_name,
                "source": {"path": str(source.relative_to(output)), **identity(source)},
                "commands": {},
                "status": "running",
            }
            report["cases"].append(case)
            for name, flags in (
                ("default", []),
                ("explicit1024", ["-B1024"]),
                ("explicit64", ["-B64"]),
            ):
                case["commands"][name] = run_frontend(
                    frontend, output, directory, source, model, name, flags, args.timeout
                )
                save_report(output, report)
            commands = case["commands"]
            all_compiled = all(compiled(result) for result in commands.values())
            case["compilationPassed"] = all_compiled
            case["defaultMatchesExplicit1024"] = all_compiled and (
                commands["default"]["artifact"]["sha256"]
                == commands["explicit1024"]["artifact"]["sha256"]
            )
            case["explicit64ChangesLayout"] = all_compiled and (
                commands["default"]["artifact"]["sha256"]
                != commands["explicit64"]["artifact"]["sha256"]
            )
            case["status"] = (
                "passed"
                if all_compiled
                and case["defaultMatchesExplicit1024"]
                and case["explicit64ChangesLayout"]
                else "failed"
            )
            save_report(output, report)

    directory = output / "invalid-flags"
    directory.mkdir(parents=True, exist_ok=True)
    source = directory / "input.p"
    source.write_text(FIXTURES["text"], encoding="ascii")
    for index, flag in enumerate(INVALID_FLAGS):
        result = run_frontend(
            frontend, output, directory, source, MODELS["44"],
            "invalid-" + str(index), [flag], args.timeout,
        )
        diagnostic = (output / result["stderr"]).read_text(encoding="utf-8", errors="replace")
        rejected = (
            not result["timedOut"]
            and result["exitCode"] is not None
            and result["exitCode"] != 0
            and "bad -B flag" in diagnostic
        )
        report["invalidFlags"].append({
            "flag": flag,
            "status": "passed" if rejected else "failed",
            "command": result,
        })
        save_report(output, report)

    report["frontendUnchanged"] = identity(frontend) == original_identity
    report["summary"] = {
        "layoutCases": len(report["cases"]),
        "layoutCasesPassed": sum(case["status"] == "passed" for case in report["cases"]),
        "invalidFlags": len(report["invalidFlags"]),
        "invalidFlagsRejected": sum(case["status"] == "passed" for case in report["invalidFlags"]),
    }
    passed = (
        report["frontendUnchanged"]
        and all(case["status"] == "passed" for case in report["cases"])
        and all(case["status"] == "passed" for case in report["invalidFlags"])
    )
    report["status"] = "passed" if passed else "failed"
    if not passed:
        report["error"] = "target layout, explicit buffer, invalid flag, or frontend identity check failed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend", required=True, help="freshly built native em_pc executable")
    parser.add_argument("--output", default=".obj/wasm/pascal-file-layout", help="retained logs and JSON receipt")
    parser.add_argument("--timeout", type=int, default=30, help="per-invocation timeout in seconds")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    report = {"schemaVersion": 1, "status": "running", "cases": [], "invalidFlags": []}
    try:
        qualify(args, output, report)
    except Exception as exc:
        report["status"] = "failed"
        report["error"] = str(exc)
    save_report(output, report)
    print(json.dumps({"status": report["status"], "summary": report.get("summary"), "report": str(output / "qualification.json")}))
    if report["status"] != "passed":
        print(report.get("error", "Pascal file layout qualification failed"), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
