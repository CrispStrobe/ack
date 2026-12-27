#!/usr/bin/env python3
"""Run the target qualification kit (PLAN P3 T-S1).

Compiles every program in tests/targets/programs for one or more platforms with
an installed ACK, executes it with that platform's runner, and writes a JSON
receipt per platform: compile status, exact output match, artifact bytes, ROM
and RAM sizes where the output format carries them, CPU time, and the
max-stack-depth probe measurement.

The runners themselves live in tests/targets/runners.json; each is one command
template, so a new platform plugs in without touching this script.
"""

import argparse
import hashlib
import json
import os
import platform as host_platform
import re
import resource
import selectors
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROGRAMS = HERE / "programs"
CONFIG = HERE / "runners.json"
LANGUAGES = ("c", "pascal", "modula2", "basic")
PROBE_DIR = PROGRAMS / "pascal" / "probes"
EM_MAGIC = 0x0EAD
STACK_PROBE_LINE = re.compile(r"^depth (\d+) span (\d+) stride (\d+)$")
STACK_PROBE = "stackprobe.c"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    return sha(Path(path).read_bytes())


def printable(data):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return text if all(32 <= ord(ch) < 127 or ch in "\n\r\t" for ch in text) else None


def tool(path):
    if path is None:
        return None
    with Path(path).open("rb") as stream:
        data = stream.read()
    return {"path": str(path), "bytes": len(data), "sha256": sha(data)}


def expand(template, values):
    """Expand one command template; an empty expansion drops its argument."""
    result = []
    for argument in template:
        try:
            text = argument.format(**values)
        except KeyError as error:
            raise SystemExit("unknown placeholder %s in runner template %r" % (error, argument))
        if text != "":
            result.append(text)
    return result


def cpu_times():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def em_sizes(data):
    """Sizes from the EM load-file header (util/int/read.c reads the same)."""
    if len(data) < 16:
        return None
    magic = int.from_bytes(data[0:2], "little")
    if magic != EM_MAGIC:
        return None
    wordsize = int.from_bytes(data[8:10], "little")
    pointersize = int.from_bytes(data[10:12], "little")
    if wordsize not in (2, 4) or pointersize not in (2, 4):
        return None
    fields = {}
    offset = 16
    for name in ("textBytes", "dataBytes", "procedureDescriptors", "entry",
                 "lineBytes", "bssBytes"):
        if len(data) < offset + pointersize:
            return None
        fields[name] = int.from_bytes(data[offset:offset + pointersize], "little")
        offset += pointersize
    fields.update(wordsize=wordsize, pointersize=pointersize)
    return fields


def artifact_sizes(fmt, path):
    data = path.read_bytes()
    sizes = {"artifactBytes": len(data)}
    if fmt == "em":
        details = em_sizes(data)
        if details is None:
            sizes["warning"] = "not an EM load file"
        else:
            sizes.update(details)
            # The EM text segment is the ROM image; code plus data plus the
            # cleared BSS is the RAM the program needs below the stack.
            sizes["romBytes"] = details["textBytes"]
            sizes["ramBytes"] = details["dataBytes"] + details["bssBytes"]
    elif fmt == "rom":
        sizes["romBytes"] = len(data)
    elif fmt == "pc86-floppy":
        sizes["romBytes"] = len(data)
        sizes["bootSectorBytes"] = 512
    elif fmt == "com":
        sizes["loadBytes"] = len(data)
    elif fmt == "elf32":
        sizes.update(elf_sizes(data))
    return sizes


def elf_sizes(data):
    """Segment and section byte counts from a little-endian ELF32 image."""
    if len(data) < 52 or data[:4] != b"\x7fELF":
        return {"warning": "not an ELF image"}
    def u16(at):
        return int.from_bytes(data[at:at + 2], "little")
    def u32(at):
        return int.from_bytes(data[at:at + 4], "little")
    if data[4] != 1 or u16(18) != 3:
        return {"warning": "not a little-endian i386 ELF"}
    program_offset, program_size, program_count = u32(28), u16(42), u16(44)
    loadable = 0
    for index in range(program_count):
        at = program_offset + index * program_size
        if at + 32 > len(data):
            break
        if u32(at) == 1:  # PT_LOAD
            loadable += u32(at + 16)  # p_filesz
    return {"loadBytes": loadable}


def canonical_console(data, spec):
    """Normalise a platform console stream for exact comparison."""
    text = data.decode("latin-1")
    for ending in spec.get("line_endings", ["\r\n"]):
        text = text.replace(ending, "\n")
    for pattern in spec.get("strip", []):
        text = re.sub(pattern, "", text, flags=re.S)
    if spec.get("strip_trailing_blank", True):
        text = text.rstrip(" \t\x00")
    return text


def run_command(argv, cwd, stdin_data, timeout, read_until=None):
    """Run one guest; bounded, with CPU and wall timing."""
    record = {"argv": argv, "timeoutSeconds": timeout,
              "stdinBytes": len(stdin_data), "exitCode": None,
              "timedOut": False, "cpuSeconds": None, "wallSeconds": None,
              "stdout": b"", "stderr": b""}
    started_cpu = cpu_times()
    started_wall = time.monotonic()
    process = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    with process:
        if read_until is None:
            try:
                stdout, stderr = process.communicate(stdin_data, timeout=timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                stdout, stderr = process.communicate()
                record["timedOut"] = True
        else:
            # Boot images halt without exiting. Drain both pipes while waiting
            # for the marker, including when the guest stops reading input.
            marker = read_until.encode("latin-1")
            streams = {process.stdout: bytearray(), process.stderr: bytearray()}
            stdout, stderr = streams.values()
            deadline = started_wall + timeout
            with selectors.DefaultSelector() as poll:
                for pipe in streams:
                    poll.register(pipe, selectors.EVENT_READ)
                if stdin_data:
                    poll.register(process.stdin, selectors.EVENT_WRITE)
                else:
                    process.stdin.close()
                while marker not in stdout and not process.stdout.closed:
                    left = deadline - time.monotonic()
                    if left <= 0:
                        record["timedOut"] = True
                        break
                    for key, _ in poll.select(left):
                        pipe = key.fileobj
                        if pipe is process.stdin:
                            try:
                                stdin_data = stdin_data[os.write(pipe.fileno(), stdin_data[:512]):]
                            except BrokenPipeError:
                                stdin_data = b""
                            if stdin_data:
                                continue
                        else:
                            chunk = pipe.read1(4096)
                            if chunk:
                                streams[pipe].extend(chunk)
                                continue
                        poll.unregister(pipe)
                        pipe.close()
            record["markerSeen"] = marker in stdout
            process.kill()
            process.wait()
            stdout, stderr = bytes(stdout), bytes(stderr)
    record["wallSeconds"] = round(time.monotonic() - started_wall, 4)
    record["cpuSeconds"] = round(cpu_times() - started_cpu, 4)
    record["exitCode"] = process.returncode
    record["stdout"] = stdout
    record["stderr"] = stderr
    return record


def discover():
    """Every program with a source and an .expect, plus the Pascal probes."""
    found = []
    for language in LANGUAGES:
        directory = PROGRAMS / language
        if not directory.is_dir():
            continue
        for source in sorted(directory.iterdir()):
            if source.is_file() and source.suffix not in (".expect", ".stdin"):
                expect = source.with_suffix(".expect")
                if expect.is_file():
                    found.append({"language": language, "kind": "program",
                                  "comparison": "exact", "source": source,
                                  "expect": expect})
    if PROBE_DIR.is_dir():
        for source in sorted(PROBE_DIR.glob("*.pas")):
            expect = source.with_suffix(".expect")
            if expect.is_file():
                found.append({"language": "pascal", "kind": "probe",
                              "comparison": "tokens", "source": source,
                              "expect": expect})
    return found


def compile_program(ack, platform_conf, program, work, opt_flags, staging, obj):
    suffix = platform_conf["artifacts"]["suffix"]
    artifact = work / (program["source"].stem + suffix)
    artifact.unlink(missing_ok=True)
    values = {"ack": str(ack), "model": platform_conf["model"],
              "opt": " ".join(opt_flags), "source": str(program["source"]),
              "artifact": str(artifact), "work": str(work),
              "staging": str(staging), "obj": str(obj)}
    argv = expand(platform_conf["compile"], values)
    record = {"argv": argv}
    try:
        done = subprocess.run(argv, cwd=work, capture_output=True, timeout=120,
                              env=dict(os.environ, ACKDIR=str(staging)))
        record.update(exitCode=done.returncode,
                      stdoutHex=done.stdout.hex(), stderr=done.stderr.hex())
        record["stderr"] = done.stderr.decode("latin-1")
    except subprocess.TimeoutExpired:
        record.update(exitCode=None, timedOut=True,
                      stdoutHex="", stderrHex="")
        return record, None
    if done.returncode == 0 and artifact.is_file() and artifact.stat().st_size:
        return record, artifact
    if done.returncode == 0:
        record["stderr"] = (record.get("stderr", "")
                            + "\nACK returned success without a nonempty artifact")
        record["exitCode"] = -1
    return record, None


def eater_metrics(actual):
    """Only accept measurements from a complete ACK ROM run."""
    if actual["exitCode"] != 0:
        return None
    try:
        data = json.loads(actual["stderr"])
    except ValueError:
        return None
    if not isinstance(data, dict) or data.get("eot") is not True:
        return None
    # The GPASCAL preset runs at 1 MHz. Allow the last instruction to finish.
    bounds = {"cycles": (1, 20_000_010), "ramBytes": (1, 0x4000),
              "heapEnd": (0x200, 0x3f00), "hardwareStackBytes": (1, 256),
              "softwareStackBytes": (1, 0x3ff0)}
    for field, (low, high) in bounds.items():
        value = data.get(field)
        if type(value) is not int or not low <= value <= high:
            return None
    if data["heapEnd"] + data["softwareStackBytes"] > 0x3ff0:
        return None
    return {field: data[field] for field in bounds}


def run_program(platform_conf, artifact, work, stdin_data, timeout, emulator,
                dosbox, staging, obj, expected, runner_paths):
    console = platform_conf.get("console", {})
    if platform_conf.get("run_runner") == "dosbox":
        return run_dos(artifact, work, stdin_data, timeout, dosbox, staging,
                       obj, expected)
    values = {"artifact": str(artifact), "work": str(work),
              "emulator": emulator or "", "staging": str(staging),
              "obj": str(obj), "ack": str(staging / "bin/ack"),
              "model": platform_conf["model"], "opt": "", "source": ""}
    argv = expand(platform_conf["run"], {**values, **runner_paths})
    actual = run_command(argv, work, stdin_data, timeout,
                         read_until=console.get("read_until"))
    if platform_conf.get("run_runner") == "eater65c02":
        actual["boardMetrics"] = eater_metrics(actual)
    return actual


def run_dos(artifact, work, stdin_data, timeout, dosbox, staging, obj, expected):
    """MS-DOS: constraints live in scripts/dos_execution.py (INT 21h launcher)."""
    if not dosbox:
        raise MissingRunner(
            "DOS execution needs --dosbox (or ACK_DOSBOX): no emulator is "
            "packaged with ACK")
    sys.path.insert(0, str(ROOT / "scripts"))
    import dos_execution
    prepared = dos_execution.prepare_dos86_runner(staging / "bin/ack", dosbox,
                                                  "dosbox-x",
                                                  work / "dos-runner", timeout)
    started_cpu = cpu_times()
    started_wall = time.monotonic()
    report = dos_execution.execute_dos_artifact(artifact, expected,
                                               prepared, work / "dos-run",
                                               timeout)
    outdir = work / "dos-run"
    def read(name):
        path = outdir / name
        return path.read_bytes() if path.is_file() else b""
    termination = report.get("termination") or {}
    return {"argv": report.get("command", []),
            "exitCode": termination.get("code"),
            "timedOut": report.get("timedOut", False),
            "cpuSeconds": round(cpu_times() - started_cpu, 4),
            "wallSeconds": round(time.monotonic() - started_wall, 4),
            "stdout": read("STDOUT.TXT"), "stderr": read("STDERR.TXT"),
            "dosStatus": report.get("status"),
            "dosTermination": termination}


class MissingRunner(RuntimeError):
    pass


def compare(program, actual, platform_conf, stack_probe):
    """Exact stdout comparison after console normalisation."""
    expected = program["expect"].read_text()
    text = canonical_console(actual["stdout"], platform_conf.get("console", {}))
    measurement = None
    if stack_probe:
        kept = []
        for line in text.split("\n"):
            found = STACK_PROBE_LINE.match(line)
            if found:
                measurement = {"depth": int(found.group(1)),
                               "spanBytes": int(found.group(2)),
                               "strideBytes": int(found.group(3))}
            else:
                kept.append(line)
        text = "\n".join(kept)
    if not platform_conf.get("console", {}).get("exact_newline") and not text.endswith("\n"):
        text += "\n"
    result = {"expected": expected, "actual": text}
    if program.get("comparison") == "tokens":
        # The corpus fixtures carry no field widths, so their expected output
        # is compared token by token (whitespace collapsed), as the corpus
        # harness does; the kit's own programs are compared byte exactly.
        same = " ".join(expected.split()) == " ".join(text.split())
    else:
        same = expected == text
    if actual["timedOut"]:
        result["status"] = "timeout"
    elif platform_conf.get("run_runner") == "eater65c02" and not actual.get("boardMetrics"):
        result.update(status="failed", reason="missing or invalid EOT or board measurements")
    elif platform_conf.get("exit_status") and actual["exitCode"] != 0:
        result.update(status="failed", reason="unexpected exit status")
    elif actual.get("dosStatus", "passed") != "passed":
        result.update(status="failed", reason="DOS execution failed")
    elif platform_conf.get("console", {}).get("read_until") and not actual.get("markerSeen"):
        result.update(status="failed", reason="missing halt marker")
    else:
        result["status"] = "passed" if same else "failed"
    return result, measurement


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--staging", type=Path, required=True,
                        help="ACK installation directory (bin/ack, lib/ack)")
    parser.add_argument("--platform", action="append",
                        help="platform name from runners.json (repeatable); default all")
    parser.add_argument("--program", action="append",
                        help="limit to these program names (repeatable)")
    parser.add_argument("--opt", default="0", help="optimization flag set (0 or 1)")
    parser.add_argument("--output", type=Path, default=Path(".obj/targets"),
                        help="receipt directory")
    parser.add_argument("--emulator", help="host runner prefix for linux386, e.g. qemu-i386")
    parser.add_argument("--dosbox", help="DOSBox-X executable for msdos86")
    parser.add_argument("--bw-board", type=Path, default=os.environ.get("BW_BOARD"),
                        help="cw-board checkout for eater65c02 (or set BW_BOARD)")
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--list", action="store_true", help="list platforms and programs")
    args = parser.parse_args(argv)

    config = json.loads(CONFIG.read_text())
    platforms = config["platforms"]
    programs = discover()
    if args.list:
        for name, spec in platforms.items():
            print("%-10s model %-8s languages %s" %
                  (name, spec["model"], ",".join(spec["languages"])))
        for program in programs:
            print("%-10s %-7s %s" % (program["language"], program["kind"],
                                     program["source"].relative_to(HERE)))
        return 0

    names = {name for p in programs for name in
             (p["source"].stem, p["language"] + "/" + p["source"].stem)}
    unknown = set(args.program or []) - names
    if unknown:
        parser.error("unknown program(s): " + ", ".join(sorted(unknown)))
    staging = args.staging.resolve()
    ack = staging / "bin/ack"
    if not ack.is_file():
        raise SystemExit("no ACK driver at %s" % ack)
    obj = staging.parent
    opt_flags = config["defaults"]["optimization"][args.opt]
    selected = args.platform or list(platforms)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    dosbox = args.dosbox or os.environ.get("ACK_DOSBOX")
    board = (args.bw_board or ROOT.parent / "bw-board-master").resolve()
    runner_paths = {"root": str(ROOT), "board": str(board), "node": shutil.which("node") or "node"}
    refusals = config.get("refusals", {})
    capabilities = config.get("capabilities", {})

    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain",
                                 "--untracked-files=no"], cwd=ROOT,
                                capture_output=True, text=True).stdout.strip())
    toolchain = {"ack": tool(ack), "revision": revision, "dirty": dirty,
                 "host": {"system": host_platform.system(),
                          "machine": host_platform.machine(),
                          "python": host_platform.python_version()}}

    all_ok = True
    summaries = []
    for name in selected:
        if name not in platforms:
            raise SystemExit("unknown platform %s" % name)
        spec = platforms[name]
        receipt = {"schemaVersion": 1, "kit": "tests/targets", "platform": name,
                   "model": spec["model"], "toolchain": toolchain,
                   "optimization": args.opt,
                   "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "runner": {"run": spec.get("run"),
                              "emulator": args.emulator or None,
                              "runRunner": spec.get("run_runner", "process"),
                              "console": spec.get("console", {}),
                              "notes": spec.get("notes", "")},
                   "programs": []}
        if spec.get("unavailable"):
            receipt["status"] = "skipped"
            receipt["reason"] = spec["unavailable"]
            if args.platform:
                all_ok = False
            summaries.append((name, "skipped", 0, 0, 0, 0, 0))
            (output / ("%s.json" % name)).write_text(json.dumps(receipt, indent=2) + "\n")
            print("%s: skipped (%s)" % (name, receipt["reason"]))
            continue
        if spec.get("run_runner") == "dosbox" and not dosbox:
            receipt["status"] = "skipped"
            receipt["reason"] = ("DOS execution needs --dosbox or ACK_DOSBOX; "
                                 "no emulator is packaged with ACK")
            if args.platform:
                all_ok = False
            summaries.append((name, "skipped", 0, 0, 0, 0, 0))
            (output / ("%s.json" % name)).write_text(json.dumps(receipt, indent=2) + "\n")
            print("%s: skipped (%s)" % (name, receipt["reason"]))
            continue
        missing = [path for path in expand(
            spec.get("requires", []) + spec.get("runner_sources", []),
            {**runner_paths, "staging": str(staging), "obj": str(obj), "ack": str(ack),
             "artifact": "", "model": spec["model"], "opt": "",
             "source": "", "work": "", "emulator": ""})
            if not Path(path).is_file()]
        if missing:
            receipt["status"] = "skipped"
            receipt["reason"] = "missing runner or toolchain: " + ", ".join(missing)
            if args.platform:
                all_ok = False
            summaries.append((name, "skipped", 0, 0, 0, 0, 0))
            (output / ("%s.json" % name)).write_text(json.dumps(receipt, indent=2) + "\n")
            print("%s: skipped (%s)" % (name, receipt["reason"]))
            continue
        expanded_run = expand(spec.get("run", []),
                              {**runner_paths, "staging": str(staging), "obj": str(obj),
                               "artifact": "", "model": spec["model"],
                               "opt": "", "source": "", "work": "",
                               "emulator": args.emulator or ""})
        executable = []
        for argument in expanded_run[:2 if args.emulator and "{emulator}" in spec.get("run", []) else 1]:
            resolved = shutil.which(argument) or argument
            if Path(resolved).is_file():
                executable.append(tool(resolved))
        executable.extend(tool(path) for path in expand(spec.get("runner_sources", []), runner_paths))
        receipt["runner"]["executable"] = executable
        work_root = output / name / "work"
        counts = {"passed": 0, "failed": 0, "skipped": 0, "refused": 0, "timeout": 0}
        for program in programs:
            relative = program["source"].relative_to(HERE).as_posix()
            key = relative[len("programs/"):] if relative.startswith("programs/") else relative
            row = {"name": program["language"] + "/" + program["source"].stem,
                   "language": program["language"],
                   "kind": program["kind"],
                   "source": {"path": relative,
                              "sha256": sha_file(program["source"])},
                   "expect": {"path": program["expect"].relative_to(HERE).as_posix(),
                              "sha256": sha_file(program["expect"])}}
            if args.program and row["name"] not in args.program \
                    and program["source"].stem not in args.program:
                continue
            unsupported = capabilities.get(program["language"], {}).get(
                "unsupported", {}).get(program["source"].stem)
            if program["language"] not in spec["languages"]:
                row["status"] = "skipped"
                row["reason"] = "%s has no %s route on %s" % (
                    name, program["language"], spec["model"])
                counts["skipped"] += 1
                receipt["programs"].append(row)
                continue
            if unsupported:
                row["status"] = "skipped"
                row["reason"] = unsupported
                counts["skipped"] += 1
                receipt["programs"].append(row)
                continue
            work = work_root / relative.replace("/", "-")
            shutil.rmtree(work, ignore_errors=True)
            work.mkdir(parents=True)
            stdin_path = program["source"].with_suffix(".stdin")
            stdin_data = stdin_path.read_bytes() if stdin_path.is_file() else b""
            compiled, artifact = compile_program(ack, spec, program, work,
                                                 opt_flags, staging, obj)
            row["compile"] = compiled
            restricted = spec.get("restrictions", {}).get(key)
            if restricted:
                row["status"] = "skipped"
                row["reason"] = restricted
                counts["skipped"] += 1
                receipt["programs"].append(row)
                print("%s/%s: skipped (restriction)" % (name, row["name"]))
                continue
            if key in refusals:
                if compiled.get("exitCode") not in (0, None) and artifact is None:
                    row["status"] = "refused"
                    row["reason"] = refusals[key]
                    counts["refused"] += 1
                else:
                    row["status"] = "failed"
                    row["reason"] = ("expected ACK to refuse this program, but "
                                     "compilation succeeded")
                    counts["failed"] += 1
                receipt["programs"].append(row)
                print("%s/%s: %s" % (name, row["name"], row["status"]))
                continue
            if artifact is None:
                row["status"] = "failed"
                row["reason"] = "compilation failed"
                counts["failed"] += 1
                receipt["programs"].append(row)
                print("%s/%s: compile FAILED" % (name, row["name"]))
                continue
            sizes = artifact_sizes(spec["artifacts"]["format"], artifact)
            sizes["sha256"] = sha_file(artifact)
            row["artifact"] = sizes
            stack_probe = program["source"].name == STACK_PROBE
            actual = run_program(spec, artifact, work, stdin_data, args.timeout,
                                 args.emulator, dosbox, staging, obj,
                                 program["expect"].read_text(), runner_paths)
            row["run"] = {"argv": actual["argv"], "exitCode": actual["exitCode"],
                          "timedOut": actual["timedOut"],
                          "cpuSeconds": actual["cpuSeconds"],
                          "wallSeconds": actual["wallSeconds"],
                          "stdoutSha256": sha(actual["stdout"]),
                          "stdoutText": printable(actual["stdout"]),
                          "stdoutHex": actual["stdout"].hex(),
                          "stderrHex": actual["stderr"].hex()}
            for field in ("markerSeen", "dosStatus"):
                if field in actual:
                    row["run"][field] = actual[field]
            if "dosTermination" in actual:
                row["run"]["dosTermination"] = actual["dosTermination"]
            row["measurements"] = {"cpuSeconds": actual["cpuSeconds"],
                                   "wallSeconds": actual["wallSeconds"],
                                   "romBytes": sizes.get("romBytes"),
                                   "ramBytes": sizes.get("ramBytes"),
                                   "loadBytes": sizes.get("loadBytes")}
            result, measurement = compare(program, actual, spec, stack_probe)
            if "boardMetrics" in actual:
                row["run"]["eot"] = actual["boardMetrics"] is not None
                if actual["boardMetrics"]:
                    row["measurements"].update(actual["boardMetrics"])
            row["match"] = result
            row["status"] = result["status"]
            if stack_probe:
                row["measurements"]["stackProbe"] = measurement
                if measurement is None:
                    row["measurements"]["stackProbe"] = \
                        {"error": "probe printed no measurement line"}
                    row["status"] = "failed"
            counts[row["status"]] = counts.get(row["status"], 0) + 1
            receipt["programs"].append(row)
            print("%s/%s: %s (cpu %ss)" % (name, row["name"], row["status"],
                                           actual["cpuSeconds"]))
        ran = counts["passed"] + counts["refused"] + counts["failed"] + counts["timeout"]
        ok = ran > 0 and counts["failed"] == 0 and counts["timeout"] == 0
        if not ran:
            receipt["reason"] = "no applicable programs executed"
        all_ok = all_ok and ok
        receipt["summary"] = dict(counts, ok=ok)
        receipt["status"] = "passed" if ok else "failed"
        (output / ("%s.json" % name)).write_text(json.dumps(receipt, indent=2) + "\n")
        summaries.append((name, receipt["status"], counts["passed"],
                          counts["failed"], counts["skipped"],
                          counts["refused"], counts["timeout"]))
    print()
    print("%-10s %-8s %6s %6s %7s %7s %7s" % ("platform", "status", "passed",
                                              "failed", "skipped", "refused",
                                              "timeout"))
    for row in summaries:
        print("%-10s %-8s %6d %6d %7d %7d %7d" % row)
    print("receipts: %s" % output)
    return 0 if all_ok and any(row[1] == "passed" for row in summaries) else 1


if __name__ == "__main__":
    raise SystemExit(main())
