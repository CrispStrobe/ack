#!/usr/bin/env python3
"""Execute the extracted Linux runner with real EM22 and EM44 load images."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tarfile
import tempfile


FIXTURES = Path(__file__).resolve().parent
FILES = {"bin/em_int", "RUNNER.json", "SOURCE.json",
         "share/doc/ack/Copyright", "share/doc/ack/SOURCE.txt"}


def check(condition, description):
    if not condition:
        raise ValueError(description)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(cmd, directory, env):
    return subprocess.run(cmd, cwd=directory, env=env, input=b"", capture_output=True, timeout=60)


def qualify(sdk, archive, work):
    compiler = work / "compiler"
    with tarfile.open(sdk, "r:gz") as source:
        source.extractall(compiler, filter="data")
    stage = compiler / "ack"
    scratch = work / "objects"
    scratch.mkdir()
    images = {}
    for model, stem in (("em22", "program22"), ("em44", "program")):
        image = work / (model + ".out")
        build = run([stage / "bin/ack", "-m" + model, "-.c", "-O0", FIXTURES / (stem + ".e"), "-o", image],
                    scratch, dict(os.environ, ACKDIR=str(stage), TMPDIR=str(scratch)))
        check(build.returncode == 0, f"linking {model} failed: {build.stderr!r}")
        data = image.read_bytes()
        size = int(model[-1])
        check(data[:2] == b"\xad\x0e" and data[6:12] == bytes([3, 0, size, 0, size, 0]),
              f"unexpected load image for {model}")
        images[model] = (image, (FIXTURES / (stem + ".stdout")).read_bytes())

    relocated = work / "relocated installation"
    with tarfile.open(archive, "r:gz") as product:
        names = [m.name for m in product.getmembers() if not m.isdir()]
        expected = {"ack-em-runner/" + name for name in FILES}
        check(set(names) == expected and len(names) == len(expected), "unexpected runner contents")
        for name in expected:
            check(product.getmember(name).isfile(), f"expected a regular file at {name}")
        product.extractall(relocated, filter="data")
    runner = relocated / "ack-em-runner"
    binary = runner / "bin/em_int"
    for path in FILES - {"bin/em_int", "RUNNER.json"}:
        check((runner / path).read_bytes() == (stage / path).read_bytes(), f"SDK mismatch for {path}")
    check(binary.read_bytes() == (stage / "lib/ack/em_int").read_bytes(), "interpreter differs from SDK")
    source = json.loads((runner / "SOURCE.json").read_bytes())
    spec = json.loads((runner / "RUNNER.json").read_bytes())["runner"]
    check(all(spec.get(name) == version for name, version in
              (("imageVersion", 3), ("runtimeVersion", 1), ("apiVersion", 1), ("profileVersion", 1))),
          "unexpected runner or image version")
    check(spec["entrypoint"] == "bin/em_int" and spec["models"] == list(images), "unexpected runner interface")

    # No compiler installation or compiler environment is available to the child.
    shutil.rmtree(compiler)
    env = {"LANG": "C", "PATH": str(work / "no-tools")}
    cases = []
    def execute(name, image, options=()):
        directory = work / name
        directory.mkdir()
        result = run([binary, *options, image], directory, env)
        messages = (directory / "int.mess").read_bytes()
        cases.append({"name": name, "status": result.returncode, "stdoutSha256": sha(result.stdout)})
        return result, messages

    def normal(model, suffix):
        image, expected = images[model]
        result, _ = execute(model + suffix, image)
        check((result.returncode, result.stdout, result.stderr) == (42, expected, b""),
              f"{model}{suffix}: status {result.returncode}, stdout {result.stdout!r}, stderr {result.stderr!r}")

    for model, (image, _) in images.items():
        normal(model, "-before")
        stop, messages = execute(model + "-budget", image, ["-n10"])
        diag = re.search(rb"instruction limit of 10 exceeded \(10 executed, next EM PC (\d+)\)\n$", stop.stderr)
        check(stop.returncode == -signal.SIGXCPU and diag and not stop.stdout, f"{model} budget: {stop.stderr!r}")
        pc = int(diag[1])
        check(f"program stopped at next EM PC {pc}".encode() in messages, f"{model}: budget message and stderr disagree")
        cases[-1].update(instructionsExecuted=10, nextPC=pc)
        bad = work / (model + "-wrong-version.out")
        data = bytearray(image.read_bytes())
        data[6:8] = (4).to_bytes(2, "little")
        bad.write_bytes(data)
        result, messages = execute(model + "-version", bad)
        check(result.returncode == 1 and not result.stdout and b"Incorrect version number in loadfile" in result.stderr
              and b"Incorrect version number in loadfile" in messages, f"{model}: unexpected version response")
        normal(model, "-after")
    return {"schemaVersion": 1, "sourceRevision": source["revision"], "sourceTree": source["sourceTree"],
            "compilerOptimizationArgument": "-O0", "sdkSha256": sha(sdk.read_bytes()), "archiveSha256": sha(archive.read_bytes()),
            "interpreterSha256": sha(binary.read_bytes()),
            "images": {k: sha(path.read_bytes()) for k, (path, _) in images.items()}, "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    args.receipt.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix="ack-native-runner-") as directory:
        report = qualify(args.sdk.resolve(), args.archive.resolve(), Path(directory))
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Passed {len(report['cases'])} relocated native runs, source {report['sourceRevision']}")


if __name__ == "__main__":
    main()
