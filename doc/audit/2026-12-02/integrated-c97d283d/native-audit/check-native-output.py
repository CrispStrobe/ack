#!/usr/bin/env python3
"""Run the verified current native compiler through the repaired section oracle.

Twelve outputs cover two EM optimization settings, three backend modes and
the user/library code-window flags. This executes host compiler tools only;
it does not execute target applications or a hosted Wasm compiler.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True

REVISION = "c97d283d8df9c5500991f0750dde1b30de3207ed"
ORACLE_REVISION = "5d8cb3340bcd1f14f646e859a7f7abaf8ba773a3"
FIXTURE = "tests/wasm/i51-code-window-output.e"
ORACLE = "scripts/test-i51-output.py"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--oracle-checkout", type=Path, required=True)
    parser.add_argument("--installation", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--package-audit", type=Path, help="directory containing installation-inventory.json")
    parser.add_argument("--output", type=Path, help="fresh report directory; defaults to this script's directory")
    args = parser.parse_args()
    saved = Path(__file__).resolve().parent
    evidence = (args.output or saved).resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    output = args.scratch.resolve() / "code-window"
    output.mkdir(parents=True, exist_ok=False)
    stage = args.installation.resolve()

    def git(revision, path):
        return subprocess.check_output(["git", "-C", str(args.repository), "show", revision + ":" + path], timeout=30)

    fixture = git(REVISION, FIXTURE)
    baseline = git(REVISION, ORACLE)
    fixed = git(ORACLE_REVISION, ORACLE)
    require((args.oracle_checkout / ORACLE).read_bytes() == fixed, "fixed oracle differs from its reviewed commit")
    (evidence / "oracle-before.py").write_bytes(baseline)
    (evidence / "oracle-after.py").write_bytes(fixed)
    (evidence / "i51-code-window-output.e").write_bytes(fixture)
    old_gate = load_module(evidence / "oracle-before.py", "native_old_oracle")
    gate = load_module(evidence / "oracle-after.py", "native_fixed_oracle")
    inventory = json.loads(((args.package_audit or evidence) / "installation-inventory.json").read_text())

    def verify_installation():
        observed = {path.relative_to(stage).as_posix() for path in stage.rglob("*") if path.is_file()}
        require(observed == {row["path"] for row in inventory}, "installation membership changed")
        for row in inventory:
            path = stage / row["path"]
            require(path.stat().st_mode & 0o777 == row["mode"] and sha(path.read_bytes()) == row["sha256"],
                    "installation bytes/mode changed: " + row["path"])

    verify_installation()
    report = {"status": "running", "compilerRevision": REVISION, "oracleRevision": ORACLE_REVISION,
              "scope": "Actual native host compiler output and oracle corruption controls; no Wasm or target application execution",
              "host": platform.platform(), "python": sys.version,
              "inputs": {FIXTURE: sha(fixture), "before/" + ORACLE: sha(baseline), "after/" + ORACLE: sha(fixed)},
              "tools": {relative: sha((stage / relative).read_bytes()) for relative in ("bin/ack", "lib/ack/stc12/be")},
              "compileCommands": [], "outputs": [], "corruptions": []}
    save(evidence / "native-output-audit.json", report)

    def run(command, cwd, environment, prefix, timeout):
        result = subprocess.run(command, cwd=cwd, env=os.environ | environment,
                                capture_output=True, timeout=timeout)
        for name in ("stdout", "stderr"):
            prefix.with_suffix("." + name + ".bin").write_bytes(getattr(result, name))
        record = {"command": command, "cwd": str(cwd), "environmentOverrides": environment,
                  "returncode": result.returncode, "timeoutSeconds": timeout,
                  "stdoutSha256": sha(result.stdout), "stderrSha256": sha(result.stderr),
                  "stdoutHex": result.stdout.hex() if len(result.stdout) < 1024 else None,
                  "stderrHex": result.stderr.hex(), "stdoutBytes": len(result.stdout), "stderrBytes": len(result.stderr)}
        save(prefix.with_suffix(".json"), record)
        require(result.returncode == 0 and not result.stderr, "native compiler process failed")
        return result.stdout, record

    for variant, flags in (("user", ["-c"]), ("library", ["-c", "-l"])):
        for opt in (0, 1):
            directory = output / (variant + "-O" + str(opt))
            directory.mkdir()
            (directory / "main.e").write_bytes(fixture)
            command = [str(stage / "bin/ack"), "-mstc89", "-O" + str(opt), "-c.m", "-o", "input.m", "main.e"]
            _, compiled = run(command, directory, {"ACKDIR": str(stage), "I51_RA": "1", "I51_PEEP": "1"},
                              directory / "compile", 30)
            compiled["inputSha256"] = sha((directory / "input.m").read_bytes())
            report["compileCommands"].append(compiled)
            for mode, overrides in (("default", {}), ("no-peephole", {"I51_PEEP": "0"}), ("legacy", {"I51_RA": "0"})):
                result_dir = directory / mode
                result_dir.mkdir()
                assembly, observation = run([str(stage / "lib/ack/stc12/be"), *flags, "input.m"], directory,
                    {"I51_RA": "1", "I51_PEEP": "1"} | overrides, result_dir / "native", 10)
                checks = gate.code_window_checks(assembly, mode, flags)
                before_checks = old_gate.code_window_checks(assembly, mode, flags)
                require(checks == before_checks and all(checks.values()), "actual native output failed a placement check")
                row = {"variant": variant, "optimization": opt, "mode": mode, "backendArguments": flags,
                       "assembly": str((result_dir / "native.stdout.bin").relative_to(output)),
                       "assemblySha256": sha(assembly), "assemblyBytes": len(assembly), "checks": checks,
                       "process": observation, "thunkLabels": len(re.findall(rb"^\.T[0-9]+:$", assembly, re.M))}
                report["outputs"].append(row)
                if variant == "user" and opt == 0 and mode == "default":
                    match = re.search(rb"^\.T[0-9]+:\n", assembly, re.M)
                    require(match is not None, "selected actual output has no thunk to corrupt")
                    mutations = [(name, assembly[:match.start()] + b'.sect .' + name.encode() + b'\n' + assembly[match.start():])
                                 for name in ("rom", "data", "bss", "idata", "ibss")]
                    require(b'.T999999:' not in assembly, "corruption label unexpectedly collides")
                    mutations.append(("unused-bss", assembly + b'.sect .bss\n.T999999:\n\tclr a\n\tret\n'))
                    for label, corrupted in mutations:
                        old = old_gate.code_window_checks(corrupted, mode, flags)
                        new = gate.code_window_checks(corrupted, mode, flags)
                        require(all(old.values()), "baseline does not demonstrate the false acceptance")
                        require(new['instructionsInText'] is False and all(value for name, value in new.items() if name != 'instructionsInText'),
                                "fixed oracle did not specifically reject section corruption")
                        path = result_dir / ("wrong-section-" + label + ".s")
                        path.write_bytes(corrupted)
                        report["corruptions"].append({"case": label, "path": str(path.relative_to(output)),
                            "sha256": sha(corrupted), "bytes": len(corrupted), "baselineChecks": old, "fixedChecks": new})
                save(evidence / "native-output-audit.json", report)
    verify_installation()
    report.update(status="passed", compilerInstallationUnchanged=True,
                  summary={"nativeCompilerInvocations": len(report["compileCommands"]),
                           "nativeBackendInvocations": len(report["outputs"]),
                           "passingOriginalOutputs": len(report["outputs"]),
                           "rejectedActualOutputCorruptions": len(report["corruptions"]),
                           "checksPerOutput": len(report["outputs"][0]["checks"])})
    for label in ("before", "after"):
        source = args.oracle_checkout / ".obj/i51-section-oracle" / (label + ".log")
        target = evidence / ("synthetic-controls-" + label + ".log")
        if not source.is_file():
            source = saved / target.name
        if source.resolve() != target.resolve():
            shutil.copyfile(source, target)
        report["inputs"][target.name] = sha(target.read_bytes())
    shutil.copyfile(args.oracle_checkout / "tests/wasm/i51-output.py", evidence / "synthetic-controls.py")
    shutil.copytree(output, evidence / "native-output")
    save(evidence / "native-output-audit.json", report)
    print(json.dumps({"status": report["status"], **report["summary"]}))


if __name__ == "__main__":
    main()
