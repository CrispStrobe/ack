#!/usr/bin/env python3
"""Measure the historical integer-only Algol runtime on the VC4 target.

Every Pascal runtime unit is emitted by the real CPEM frontend, then compiled
by the actual RPI backend. Failed objects remain excluded from the experimental
archive and their diagnostics are recorded. Final artifact probes therefore
expose unresolved dependencies instead of using replacement success stubs.
This probe installs nothing and makes no physical-device execution claim.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ackdir", type=Path, required=True)
    parser.add_argument("--frontend", type=Path, required=True)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, required=True)
    args = parser.parse_args()
    for key in ("ackdir", "frontend", "runner", "workdir"):
        setattr(args, key, getattr(args, key).resolve())
    out = args.workdir
    out.mkdir(parents=True, exist_ok=True)
    env = os.environ | {"ACKDIR": str(args.ackdir)}
    src = ROOT / "lang/a68s/liba68s"
    report = {"scope": "unadvertised RPI historical integer-only runtime probe",
              "sources": {}, "tools": {}, "commands": [], "objects": [], "cases": []}

    def source(path):
        report["sources"][str(path.relative_to(ROOT))] = sha(path)
        return path.read_bytes()

    def run(label, command, output=None, required=False):
        row = {"step": label, "argv": [str(x) for x in command]}
        report["commands"].append(row)
        result = subprocess.run(row["argv"], cwd=out, env=env, capture_output=True, timeout=60)
        row.update(exit=result.returncode, stdout=result.stdout.decode(errors="replace"),
                   stderr=result.stderr.decode(errors="replace"))
        if output:
            output.write_bytes(result.stdout)
            row.update(stdoutFile=output.name, stdoutSha256=sha(output))
            del row["stdout"]
        if required and result.returncode:
            raise RuntimeError(label + " failed")
        return result

    try:
        source(ROOT / "scripts/probe-a68-rpi.py")
        for path in sorted(src.iterdir()):
            if path.is_file():
                source(path)
        source(ROOT / "lang/a68s/runtime.py")
        source(ROOT / "mach/vc4/ncg/table")
        source(ROOT / "plat/rpi/descr")
        for path in (args.runner, args.frontend / "tailor", args.frontend / "cpem-em44",
                     args.frontend / "a68s44", args.frontend / "init5.image",
                     args.ackdir / "bin/ack", args.ackdir / "lib/ack/rpi/ncg",
                     args.ackdir / "lib/ack/rpi/as", args.ackdir / "lib/ack/em_led"):
            report["tools"][str(path)] = sha(path)
        spec = importlib.util.spec_from_file_location("a68_runtime", ROOT / "lang/a68s/runtime.py")
        runtime = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runtime)
        # 43/44 are the original documented integer-only tailoring switches.
        runtime.BASE += " 43 44"
        report["tailoringProfile"] = runtime.BASE
        generated = out / "generated"
        saved_argv = sys.argv
        sys.argv = [str(spec.origin), "--ackdir", str(args.ackdir), "--frontend", str(args.frontend),
                    "--runner", str(args.runner), "--endian", "little", "--workdir", str(generated)]
        try:
            runtime.main()
        finally:
            sys.argv = saved_argv
        groups = runtime.source_groups()
        paths = [generated / (Path(name).stem + ".e") for name in runtime.pascal_sources()]
        paths += [generated / "globale.e"]
        paths += [src / name for name in groups["CFILES"] + groups["EFILES"] if name != "globale.e"]
        paths += [src / "ini.c"]
        ack = [args.ackdir / "bin/ack", "-mrpi", "-O1", "-P",
               "-I" + str(ROOT / "lang/pc/include"), "-I" + str(ROOT / "h"), "-I" + str(src)]
        good = []
        for path in paths:
            obj = out / (path.stem + ".o")
            result = run("compile " + path.name, ack + ["-c.o", "-o", obj, path])
            row = {"name": path.name, "sourceSha256": sha(path), "compiled": result.returncode == 0}
            if result.returncode == 0:
                good.append(obj)
                row.update(bytes=obj.stat().st_size, sha256=sha(obj))
            else:
                row["diagnostics"] = result.stderr.decode(errors="replace")
            report["objects"].append(row)
        archive = out / "liba68s-integer-probe.a"
        archive.unlink(missing_ok=True)
        run("archive compiled runtime members", [args.ackdir / "bin/aal", "cr", archive] + good, required=True)
        fixtures = {
            "empty": b'.PR POINT .PR\n.BEGIN .SKIP .END\n',
            "integer": b'.PR POINT .PR\n.BEGIN .INT S := 0; .FOR I .TO 6 .DO S +:= I*I .OD; '
                       b'.IF S /= 91 .THEN PRINT(("WRONG", NEWLINE)) .FI .END\n',
            "hello": b'.PR POINT .PR\n.BEGIN PRINT(("ACK Algol 68", NEWLINE)) .END\n',
            "nested": source(ROOT / "tests/a68-bootstrap/nested.8"),
        }
        for name, data in fixtures.items():
            algol = out / (name + ".8")
            algol.write_bytes(data)
            compact = out / (name + ".k")
            result = run("emit actual Algol " + name, [args.runner, args.frontend / "a68s44", algol,
                         compact, out / (name + ".lst"), args.frontend / "init5.image", "/dev/null"])
            row = {"name": name, "sourceSha256": sha(algol), "frontendExit": result.returncode,
                   "executed": False, "linked": False}
            report["cases"].append(row)
            if result.returncode:
                continue
            optimized = out / (name + ".m")
            run("optimize " + name, [args.ackdir / "lib/ack/em_opt", "-m10", compact], optimized, True)
            decoded = out / (name + ".e")
            run("decode " + name, [args.ackdir / "lib/ack/em_decode", optimized], decoded, True)
            decoded.write_bytes(decoded.read_bytes().replace(b"$m_a_i_n", b"$_m_a_i_n"))
            for optimization in (0, 1):
                binary = out / (name + "-O" + str(optimization) + ".img")
                result = run("link " + binary.name, [args.ackdir / "bin/ack", "-mrpi", "-.p",
                    "-O" + str(optimization), "-o", binary, decoded, archive])
                cell = row.copy() | {"optimization": optimization, "linked": result.returncode == 0}
                if result.returncode == 0:
                    cell.update(bytes=binary.stat().st_size, artifactSha256=sha(binary))
                else:
                    cell["diagnostics"] = result.stderr.decode(errors="replace")
                report["cases"].append(cell)
            report["cases"].remove(row)
    except Exception as error:
        report["stoppedAt"] = str(error)
    (out / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"compiledObjects": sum(row["compiled"] for row in report["objects"]),
        "rejectedObjects": [row["name"] for row in report["objects"] if not row["compiled"]],
        "cases": report["cases"], "stoppedAt": report.get("stoppedAt")}, indent=2))


if __name__ == "__main__":
    main()
