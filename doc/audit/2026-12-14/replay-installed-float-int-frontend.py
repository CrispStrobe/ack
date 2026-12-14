#!/usr/bin/env python3
"""Recompile retained C89 controls with the actual candidate Linux SDK."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

REV = "5438a910a1ca77b0804aff93deb82351a95cc7e6"
TREE = "0b593fd567e4838c912b55fb74fe3bb1d698533d"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sdk, inputs, output = (p.resolve() for p in (args.sdk, args.inputs, args.output))
    output.mkdir(exist_ok=False)
    manifest = json.loads((sdk / "SOURCE.json").read_bytes())
    require(manifest["revision"] == REV and manifest["sourceTree"] == TREE, "SDK source")
    names = ("bin/ack", "lib/ack/em_encode", "lib/ack/em_decode", "lib/ack/em_int",
             "lib/ack/em_cemcom.ansi", "lib/ack/cpp.ansi", "lib/ack/em_opt", "lib/ack/em_ass")
    tools = {name: sha(sdk / name) for name in names}
    require(all(value == manifest["linuxRuntime"]["sha256"][name] for name, value in tools.items()),
            "SDK tool bytes differ from package manifest")
    report = dict(status="running", revision=REV, tree=TREE, tools=tools,
                  sdkSourceSha256=sha(sdk / "SOURCE.json"), scriptSha256=sha(Path(__file__)),
                  originalReports={}, checks=[], scope="Fresh compilation and execution with the actual "
                  "installed Linux SDK. Ordinary C startup masking and explicitly unmasked C+EM "
                  "helper controls remain separate; default C types are unchanged.")
    try:
        for filename, unmasked in (("frontend.json", False), ("unmasked-frontend.json", True)):
            original = json.loads((inputs / filename).read_bytes())
            require(original["status"] == "passed", "original frontend report")
            report["originalReports"][filename] = sha(inputs / filename)
            for row in original["records"]:
                name = row["name"]
                require("/" not in name and "\\" not in name and name not in (".", ".."), "fixture name")
                previous, work = inputs / name, output / name
                work.mkdir()
                for source in (("case.c", "mask.e") if unmasked else ("case.c",)):
                    require(sha(previous / source) == row["inputs"][source]["sha256"], "original C/EM input")
                    shutil.copy2(previous / source, work / source)
                env = dict(os.environ, ACKDIR=str(sdk), TMPDIR=str(work))
                commands = []

                def execute(argv):
                    argv = [str(x) for x in argv]
                    result = subprocess.run(argv, cwd=work, env=env, capture_output=True, timeout=30)
                    record = dict(command=argv, returncode=result.returncode,
                                  stdout=result.stdout.decode(errors="replace"),
                                  stderr=result.stderr.decode(errors="replace"))
                    commands.append(record)
                    return result

                if unmasked:
                    encoded = execute([sdk / "lib/ack/em_encode", "mask.e", "mask.k"])
                    require(encoded.returncode == 0 and not encoded.stdout and not encoded.stderr,
                            name + " helper encoding")
                compiler_args = row["compiled"]["command"][1:]
                require(compiler_args[0] == "-m" + row["case"]["model"]
                        and row["case"]["model"] in ("em22", "em24", "em44")
                        and compiler_args[1] in ("-O0", "-O1")
                        and compiler_args[2:] == ["-t", "-+t", "-o", "program.out", "case.c"]
                            + (["mask.k"] if unmasked else []), name + " compiler arguments")
                result = execute([sdk / "bin/ack", *compiler_args])
                require(result.returncode == 0 and not result.stdout and not result.stderr, name + " compilation")
                require(sha(work / "program.out") == row["inputs"]["program.out"]["sha256"],
                        name + " image differs from original verified C frontend image")
                result = execute([sdk / "lib/ack/em_int", "-n1000000", "-mexecution-messages.txt", "program.out"])
                expected = 0 if unmasked else row["expectedStatus"]
                require(result.returncode == expected and not result.stdout and not result.stderr
                        and not (work / "int.core").exists(), name + " execution")
                report["checks"].append(dict(name=name, unmasked=unmasked, expectedStatus=expected,
                    commands=commands, imageSha256=sha(work / "program.out"),
                    messagesSha256=sha(work / "execution-messages.txt"),
                    sourceSha256=sha(work / "case.c"), pass_=True))
        require(len(report["checks"]) == 126 and sum(c["unmasked"] for c in report["checks"]) == 24,
                "frontend coverage")
        require(all(sha(sdk / name) == value for name, value in tools.items()), "SDK tools changed")
        report["status"] = "passed"
        report["summary"] = dict(ordinaryCChecks=96, wrongByteControls=6, unmaskedControls=24,
                                 allOriginalImagesMatch=True, freshCompilations=126, freshExecutions=126)
    except Exception as error:
        report.update(status="failed", error=str(error))
        raise
    finally:
        (output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
