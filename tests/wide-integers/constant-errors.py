#!/usr/bin/env python3
"""Check bounded C integer-constant diagnostics and unevaluated operands.

Each fixture first stops at readable EM, so a backend cannot conceal a missing
frontend diagnostic. Optional --run links the valid/unevaluated expressions
together at -O0 and -O6 and checks their independently specified results.
The required --compiler-source is a caller-declared revision, recorded apart
from this script's checkout identity and the supplied compiler's actual bytes.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[2]
WIDTH_CHECK = ("typedef char int_must_be_32_bits[sizeof(int) == 4 ? 1 : -1];\n"
               "typedef char long_long_must_be_64_bits[sizeof(long long) == 8 ? 1 : -1];\n")
CRASH = re.compile(r"died (?:with|on) signal|signal [0-9]+|segmentation fault|"
                   r"floating point exception|illegal instruction|core dumped|"
                   r"AddressSanitizer|UndefinedBehaviorSanitizer|runtime error:|"
                   r"assertion.*failed|\baborted\b|\bbus error\b", re.I)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_record(path, relative_to=None):
    return {"path": str(path.relative_to(relative_to) if relative_to else path),
            "bytes": path.stat().st_size, "sha256": sha256(path.read_bytes())}


def git_identity():
    def git(*args):
        result = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, timeout=15)
        return result.stdout if result.returncode == 0 else None
    head, tree, status, diff = (git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}"),
                               git("status", "--porcelain", "--untracked-files=normal"),
                               git("diff", "--binary", "HEAD"))
    return {"head": head.decode().strip() if head else None,
            "tree": tree.decode().strip() if tree else None,
            "status": status.decode(errors="replace").splitlines() if status is not None else None,
            "tracked_diff_sha256": sha256(diff) if diff is not None else None,
            "script": file_record(Path(__file__).resolve())}


def compiler_files(ack, ackdir, platform):
    paths = {ack}
    for relative in ("lib/ack/em_cemcom.ansi", "lib/ack/em_decode", "lib/ack/em_opt",
                     "lib/ack/em_ego", "lib/ack/em_led", "bin/aelflod",
                     "share/ack/descr/fe", "share/ack/descr/" + platform):
        path = ackdir / relative
        if not path.is_file() and Path(str(path) + ".exe").is_file():
            path = Path(str(path) + ".exe")
        if path.is_file():
            paths.add(path)
    for directory in (ackdir / "lib/ack" / platform, ackdir / "share/ack" / platform,
                      ackdir / "share/ack/ego"):
        if directory.is_dir():
            paths.update(path for path in directory.rglob("*") if path.is_file())
    return [file_record(path) for path in sorted(paths)]


def cases():
    invalid = []
    for label, minimum, suffix, width in (("int32", "(-2147483647 - 1)", "", 4),
                                        ("int64", "(-9223372036854775807LL - 1LL)", "LL", 8)):
        for operation, name, diagnostic in (("/", "division", "overflow in signed constant division"),
                                            ("%", "remainder", "overflow in signed constant remainder")):
            invalid.append({"name": label + "-minimum-" + name,
                            "expression": minimum + " " + operation + " -1" + suffix,
                            "diagnostic": diagnostic, "width": width})
        for operation, name, diagnostic in (("/", "division", "division by 0"),
                                            ("%", "remainder", "modulo by 0")):
            invalid.append({"name": label + "-zero-" + name,
                            "expression": "7" + suffix + " " + operation + " 0" + suffix,
                            "diagnostic": diagnostic, "width": width})
    for label, value, bits in (("int32", "1", 32), ("uint32", "1U", 32),
                               ("int64", "1LL", 64), ("uint64", "1ULL", 64)):
        for operation, name in (("<<", "left"), (">>", "right")):
            for count_name, count in (("negative", "-1"), ("width", str(bits)),
                                      ("over-width", str(bits + 1)),
                                      ("before-narrowing", "4294967296ULL")):
                invalid.append({"name": label + "-" + name + "-" + count_name,
                                "expression": value + " " + operation + " " + count,
                                "diagnostic": "shift count outside target type width",
                                "width": bits // 8})
    # A constant invalid count also needs a diagnostic when the left operand
    # is not constant: it never reaches the binary constant folder.
    for label, ctype, width in (("int32", "int", 4), ("int64", "long long", 8)):
        for operation, name in (("<<", "left"), (">>", "right")):
            for count_name, count in (("negative", "-1"), ("before-narrowing", "4294967296ULL")):
                invalid.append({"name": "dynamic-" + label + "-" + name + "-" + count_name,
                                "expression": "operand " + operation + " " + count,
                                "declaration": "extern " + ctype + " operand;\n",
                                "diagnostic": "shift count outside target type width", "width": width})

    valid = [
        ("uint32-maximum-divide-minus-one", "4294967295U / -1", "1U"),
        ("uint32-maximum-remainder-minus-one", "4294967295U % -1", "0U"),
        ("uint64-maximum-divide-minus-one", "18446744073709551615ULL / -1LL", "1ULL"),
        ("uint64-maximum-remainder-minus-one", "18446744073709551615ULL % -1LL", "0ULL"),
        ("int32-minimum-divide-one", "(-2147483647 - 1) / 1", "(-2147483647 - 1)"),
        ("int64-minimum-divide-one", "(-9223372036854775807LL - 1LL) / 1LL",
         "(-9223372036854775807LL - 1LL)"),
        ("int64-minimum-remainder-one", "(-9223372036854775807LL - 1LL) % 1LL", "0LL"),
        ("int64-maximum-divide-minus-one", "9223372036854775807LL / -1LL", "-9223372036854775807LL"),
        ("int32-minimum-widened-division", "(-2147483647 - 1) / -1LL", "2147483648LL"),
        ("int32-minimum-widened-remainder", "(-2147483647 - 1) % -1LL", "0LL"),
        ("signed-division", "-17LL / 3LL", "-5LL"),
        ("signed-remainder", "-17LL % 3LL", "-2LL"),
        ("int32-shift-zero", "1 << 0", "1"),
        ("promoted-char-left-eight", "(unsigned char)1 << 8", "256"),
        ("promoted-short-left-thirty", "(short)1 << 30", "1073741824"),
        ("int32-right-31", "2147483647 >> 31", "0"),
        ("uint32-left-31", "1U << 31", "2147483648U"),
        ("uint32-right-31", "4294967295U >> 31", "1U"),
        ("int64-left-31", "1LL << 31", "2147483648LL"),
        ("int64-left-32", "1LL << 32", "4294967296LL"),
        ("int64-left-62", "1LL << 62", "4611686018427387904LL"),
        ("int64-right-63", "9223372036854775807LL >> 63", "0LL"),
        ("uint64-left-zero", "1ULL << 0", "1ULL"),
        ("uint64-left-63", "1ULL << 63", "9223372036854775808ULL"),
        ("uint64-right-63", "18446744073709551615ULL >> 63", "1ULL"),
        ("above-double-exact-range", "9007199254740992ULL + 1ULL", "9007199254740993ULL"),
    ]
    accepted = [{"name": name, "expression": expression, "expected": expected,
                 "group": "valid-boundary"} for name, expression, expected in valid]

    # Cover every arithmetic failure class and both widths in each unevaluated
    # context. Include the wide shift count before its narrowing to target int.
    selected = [case for case in invalid if "minimum" in case["name"] or "zero" in case["name"]
                or case["name"] in {"int32-left-negative", "uint32-right-width",
                                    "int64-left-width", "uint64-right-negative",
                                    "int32-left-before-narrowing", "int64-right-before-narrowing"}]
    for case in selected:
        expression = "(" + case["expression"] + ")"
        for context, wrapped, expected in (
                ("and", "0 && " + expression, "0"),
                ("or", "1 || " + expression, "1"),
                ("false-arm", "0 ? " + expression + " : 23", "23"),
                ("true-arm", "1 ? 29 : " + expression, "29"),
                ("sizeof", "sizeof(" + expression + ")", str(case["width"]))):
            accepted.append({"name": "unevaluated-" + context + "-" + case["name"],
                             "expression": wrapped, "expected": expected, "group": "unevaluated"})
    return invalid, accepted


def run_command(argv, work, env, timeout, stem):
    started = time.monotonic()
    record = {"argv": list(map(str, argv)), "cwd": str(work), "ACKDIR": env["ACKDIR"],
              "timeout_seconds": timeout, "timed_out": False, "returncode": None,
              "capture_stable": True}
    paths = {name: work / (stem + "." + name) for name in ("stdout", "stderr")}
    # File-backed capture does not wait forever for inherited pipe handles
    # after the driver dies. Hash only after the required cleanup is confirmed.
    with paths["stdout"].open("xb") as stdout, paths["stderr"].open("xb") as stderr:
        try:
            process = subprocess.Popen(record["argv"], cwd=work, env=env,
                                       stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                       start_new_session=(os.name == "posix"))
        except OSError as error:
            record["spawn_error"] = str(error)
            stderr.write(str(error).encode())
        else:
            try:
                record["returncode"] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
            abnormal = (record["timed_out"] or process.returncode is not None
                        and (process.returncode < 0 or os.name == "nt" and process.returncode >= 0x80000000))
            if abnormal:
                cleanup = {"strategy": "posix-process-group" if os.name == "posix" else "windows-taskkill-tree",
                           "confirmed": False, "leader_reaped": False, "errors": []}
                record["cleanup"] = cleanup
                tree_stopped = False
                if os.name == "posix":
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                        tree_stopped = True
                    except ProcessLookupError:
                        tree_stopped = True  # The entire group has already gone.
                    except OSError as error:
                        cleanup["errors"].append(str(error))
                else:
                    # Kill the tree while the driver PID still exists. Killing
                    # only ack.exe would leave its _spawnvp compiler children.
                    system_root = env.get("SystemRoot") or env.get("SYSTEMROOT")
                    taskkill = str(Path(system_root) / "System32/taskkill.exe") if system_root else "taskkill"
                    command = [taskkill, "/PID", str(process.pid), "/T", "/F"]
                    cleanup["argv"] = command
                    cleanup["timeout_seconds"] = 5
                    cleanup["returncode"] = None
                    killer = None
                    with (work / (stem + ".cleanup.stdout")).open("xb") as kill_out, \
                         (work / (stem + ".cleanup.stderr")).open("xb") as kill_err:
                        try:
                            killer = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL,
                                                      stdout=kill_out, stderr=kill_err)
                            cleanup["returncode"] = killer.wait(timeout=5)
                            tree_stopped = cleanup["returncode"] == 0
                        except (OSError, subprocess.TimeoutExpired) as error:
                            cleanup["errors"].append(str(error))
                        finally:
                            if killer is not None and killer.poll() is None:
                                try:
                                    killer.kill()
                                except OSError as error:
                                    cleanup["errors"].append(str(error))
                                try:
                                    killer.wait(timeout=5)
                                except subprocess.TimeoutExpired as error:
                                    cleanup["errors"].append(str(error))
                    # Preserve the cleanup tool's observations even on failure;
                    # they are not described as stable compiler output.
                    cleanup["stdout_path"] = stem + ".cleanup.stdout"
                    cleanup["stderr_path"] = stem + ".cleanup.stderr"
                # A fallback stops the leader if tree cleanup failed, but does
                # not establish that its descendants stopped.
                if process.poll() is None:
                    try:
                        process.kill()
                    except OSError as error:
                        cleanup["errors"].append(str(error))
                try:
                    record["returncode"] = process.wait(timeout=5)
                    cleanup["leader_reaped"] = True
                except subprocess.TimeoutExpired as error:
                    cleanup["errors"].append(str(error))
                cleanup["confirmed"] = tree_stopped and cleanup["leader_reaped"]
                record["capture_stable"] = cleanup["confirmed"]
                if os.name == "posix":
                    record["process_group_cleanup"] = cleanup["confirmed"]
                else:
                    record["process_tree_cleanup"] = cleanup["confirmed"]
    record["duration_seconds"] = round(time.monotonic() - started, 6)
    observed = {}
    for name, path in paths.items():
        if record["capture_stable"]:
            observed[name] = path.read_bytes()
            record[name] = file_record(path, work.parent)
        else:
            observed[name] = b""
            record[name] = {"path": str(path.relative_to(work.parent)), "capture_stable": False}
    record["signal_or_sanitizer_failure"] = (
        record["returncode"] is not None
        and (record["returncode"] < 0 or os.name == "nt" and record["returncode"] >= 0x80000000)
        or bool(CRASH.search((observed["stdout"] + observed["stderr"]).decode(errors="replace"))))
    record["stderr_text"] = observed["stderr"].decode(errors="replace")
    return record


def healthy(record):
    return (record["capture_stable"] and not record["timed_out"] and not record["signal_or_sanitizer_failure"]
            and "spawn_error" not in record)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack", type=Path, required=True)
    parser.add_argument("--ackdir", type=Path, help="defaults to the supplied driver's staging root")
    parser.add_argument("--platform", default="linux386")
    parser.add_argument("--compiler-source", required=True, help="caller-declared compiler source revision")
    parser.add_argument("--output", type=Path, required=True, help="new or empty evidence directory")
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--run", action="store_true", help="also link/run accepted controls at -O0/-O6")
    parser.add_argument("--runner", help="optional runner command; implies --run, e.g. qemu-i386")
    args = parser.parse_args()
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be finite and positive")
    ack = args.ack.resolve()
    if not ack.is_file():
        parser.error("--ack must name an existing driver")
    ackdir = args.ackdir.resolve() if args.ackdir else ack.parent.parent
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        parser.error("--output must be new or empty; preserve prior evidence separately")
    output.mkdir(parents=True, exist_ok=True)
    work = output / "work"
    work.mkdir()
    env = dict(os.environ, ACKDIR=str(ackdir), LC_ALL="C")
    compiler = [ack, "-m" + args.platform]
    invalid, accepted = cases()
    report = {"schema": "ack-wide-integer-constant-errors-v1",
              "started_utc": datetime.now(timezone.utc).isoformat(), "status": "incomplete",
              "harness_source": git_identity(), "platform": args.platform,
              "required_model": {"int_bytes": 4, "long_long_bytes": 8},
              "compiler_source": {"declared_revision": args.compiler_source,
                                  "binding": "caller-declared; not inferred from the harness checkout"},
              "compiler_files_before": compiler_files(ack, ackdir, args.platform),
              "execution_requested": bool(args.run or args.runner), "cases": [], "commands": []}

    def save():
        temporary = output / "report.json.tmp"
        temporary.write_text(json.dumps(report, indent=2) + "\n")
        temporary.replace(output / "report.json")

    def command(argv, stem):
        record = run_command(argv, work, env, args.timeout, stem)
        report["commands"].append(record)
        if not record["capture_stable"]:
            report["status"] = "failed"
            report["failures"] = ["process-tree cleanup was not confirmed; remaining checks were not run"]
            save()
            raise RuntimeError(report["failures"][0] + "; retained " + str(output / "report.json"))
        return record

    def compile_case(case, reject):
        name = case["name"]
        source, artifact = work / (name + ".c"), work / (name + ".e")
        if reject and "declaration" in case:
            body = case["declaration"] + "int main(void) { return (int)(" + case["expression"] + "); }\n"
        elif reject:
            body = "long long value = (" + case["expression"] + ");\nint main(void) { return 0; }\n"
        else:
            body = "int main(void) { return ((" + case["expression"] + ") != (" + case["expected"] + ")); }\n"
        source.write_text(WIDTH_CHECK + body)
        result = command(compiler + ["-c.e", "-o", artifact, source], name)
        ok = healthy(result)
        if reject:
            ok = ok and result["returncode"] not in (0, None) and case["diagnostic"] in result["stderr_text"]
        else:
            ok = ok and result["returncode"] == 0 and artifact.is_file() and artifact.stat().st_size > 0
        entry = dict(case, stage="frontend-readable-em", expected_outcome="reject" if reject else "accept",
                     passed=bool(ok), source=file_record(source, output), command=len(report["commands"]) - 1)
        if artifact.is_file():
            entry["artifact"] = file_record(artifact, output)
        report["cases"].append(entry)
        save()

    save()
    compile_case({"name": "required-widths", "expression": "sizeof(int) == 4 && sizeof(long long) == 8",
                  "expected": "1", "group": "model"}, False)
    for case in invalid:
        compile_case(dict(case, group="evaluated-invalid"), True)
    for case in accepted:
        compile_case(case, False)

    if args.run or args.runner:
        source = work / "accepted-runtime.c"
        body = WIDTH_CHECK + "int main(void) {\n"
        for index, case in enumerate(accepted, 1):
            body += "  /* " + case["name"] + " */\n"
            body += "  if ((" + case["expression"] + ") != (" + case["expected"] + ")) return " + str(index) + ";\n"
        source.write_text(body + "  return 0;\n}\n")
        for optimization in ("-O0", "-O6"):
            name = "accepted-runtime-" + optimization[1:]
            binary = work / name
            build = command(compiler + [optimization, "-o", binary, source], name + "-build")
            build_ok = healthy(build) and build["returncode"] == 0 and binary.is_file()
            entry = {"name": name, "stage": "linked-runtime", "optimization": optimization,
                     "source": file_record(source, output), "build_command": len(report["commands"]) - 1,
                     "expected_exit": 0, "expected_stdout_hex": "", "expected_stderr_hex": "", "passed": False,
                     "assertion_order": [case["name"] for case in accepted]}
            if build_ok:
                entry["artifact"] = file_record(binary, output)
                run = command((shlex.split(args.runner) if args.runner else []) + [binary], name + "-run")
                entry["run_command"] = len(report["commands"]) - 1
                entry["passed"] = (healthy(run) and run["returncode"] == 0
                                   and (output / run["stdout"]["path"]).read_bytes() == b""
                                   and (output / run["stderr"]["path"]).read_bytes() == b"")
            report["cases"].append(entry)
            save()

    report["compiler_files_after"] = compiler_files(ack, ackdir, args.platform)
    report["compiler_files_stable"] = report["compiler_files_before"] == report["compiler_files_after"]
    report["failures"] = [case["name"] for case in report["cases"] if not case["passed"]]
    if not report["compiler_files_stable"]:
        report["failures"].append("compiler-files-changed-during-run")
    report["status"] = "failed" if report["failures"] else "passed"
    report["completed_utc"] = datetime.now(timezone.utc).isoformat()
    report["counts"] = {"checks": len(report["cases"]),
                        "frontend_rejections": len(invalid), "frontend_acceptances": len(accepted) + 1,
                        "runtime_checks": 2 if args.run or args.runner else 0,
                        "failures": len(report["failures"])}
    save()
    for name in report["failures"]:
        print("FAIL " + name)
    print("constant-errors: " + json.dumps(report["counts"], sort_keys=True))
    print("report: " + str(output / "report.json"))
    return 1 if report["failures"] else 0


if __name__ == "__main__":
    sys.exit(main())
