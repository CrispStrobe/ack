"""Build, execute and fingerprint full EM integer fixtures on all classic models."""

import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

em = runpy.run_path(str(Path(__file__).with_name("em64-values.py")))
MODELS, prefix, finish, raw, sha256 = (em[k] for k in ("MODELS", "prefix", "finish", "raw", "sha256"))
ROUTES = ("plain", "em_opt", "em_opt2")
ODD = "Illegal odd or zero argument"
FRA_WARNING = "Returned function result may be garbled"


def source_identity():
    metadata = em["source_metadata"](em["ROOT"], excluded_paths=em["BUILD_PRODUCTS"] + ("bdos.img",))
    return {key: value for key, value in metadata.items() if key != "files"}


def qualify(operation, description, fixtures):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--interpreter", type=Path)
    parser.add_argument("--baseline-interpreter", type=Path,
                        help="prove the predecessor refuses the identical valid wide-operation images")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    lib = args.staging.resolve() / "lib/ack"
    interpreter = (args.interpreter or lib / "em_int").resolve()
    baseline = args.baseline_interpreter.resolve() if args.baseline_interpreter else None
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    em["require"](not any(output.iterdir()), "use a fresh evidence directory")
    work = output / "run"
    work.mkdir()
    env = dict(os.environ, TMPDIR=str(work), TMP=str(work))
    tools = [lib / name for name in ("em_encode", "em_opt", "em_opt2", "em_ass")]
    tools += [interpreter] + ([baseline] if baseline else [])
    report = {"schemaVersion": 1, "status": "running", "scope": f"{operation.upper()}8 on EM22/24/44",
              "sourceCheckout": source_identity(), "tools": {str(path): sha256(path) for path in tools},
              "checks": [], "runtimeCases": [], "oracles": {}}

    def run(command):
        return subprocess.run(command, cwd=work, env=env, capture_output=True, timeout=30)

    def execute(name, runner, image, status, diagnostic, fra=None):
        messages = work / "int.mess"
        messages.unlink(missing_ok=True)
        result = run([runner, "-n1000000", image])
        stderr = result.stderr.decode(errors="replace")
        observed = messages.read_text(errors="replace") if messages.is_file() else ""
        ok = (result.returncode == status and not result.stdout
              and (diagnostic in stderr if diagnostic else not stderr)
              and (fra is None or (FRA_WARNING in observed) == fra))
        report["checks"].append({"name": name, "pass": ok, "status": result.returncode,
                                 "stdoutHex": result.stdout.hex(), "stderr": stderr,
                                 "messages": observed, "expectedFraWarning": fra})
        em["require"](ok, f"{name}: expected {status}, {diagnostic!r}; got {result.returncode}, {stderr!r}")

    def fixture(model, label, source, status=0, diagnostic=None, *, checked=True, before=False, fra=None):
        for route in ROUTES:
            name = f"{model}-{label}-{route}"
            text, compact, image = (output / (name + suffix) for suffix in (".e", ".k", ".out"))
            text.write_text(source)
            encoded = run([lib / "em_encode", text, compact])
            em["require"](encoded.returncode == 0, f"{name} encode: {encoded.stderr!r}")
            if route != "plain":
                optimized = run([lib / route, compact])
                em["require"](optimized.returncode == 0, f"{name} optimize: {optimized.stderr!r}")
                compact = output / (name + ".m")
                compact.write_bytes(optimized.stdout)
            assembled = run([lib / "em_ass", "-sx", "-+t" if checked else "--t", "-o", image, compact])
            em["require"](assembled.returncode == 0, f"{name} assemble: {assembled.stderr!r}")
            execute(name, interpreter, image, status, diagnostic, fra)
            case = {"name": name, "model": model, "image": image.name, "imageSha256": sha256(image),
                    "expectStatus": status, "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None}
            if diagnostic:
                case["expectStderrIncludes"] = diagnostic
            report["runtimeCases"].append(case)
            if before and baseline:
                execute(name + "-predecessor", baseline, image, 1, ODD)

    try:
        for model in MODELS:
            fixtures(model, fixture, report)
        em["require"](all(sha256(Path(path)) == digest for path, digest in report["tools"].items()),
                      "tool fingerprint changed during qualification")
        report["status"] = "passed"
    except Exception as error:
        report.update(status="failed", error=str(error))
    finally:
        report["sourceAtEnd"] = source_identity()
        if report["sourceAtEnd"] != report["sourceCheckout"]:
            report.update(status="failed", error="source changed during qualification")
        (output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{report['status']}: {len(report['checks'])} checks, {len(report['runtimeCases'])} images")
    if "error" in report:
        print(report["error"], file=sys.stderr)
    return int(report["status"] != "passed")
