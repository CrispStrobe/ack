#!/usr/bin/env python3
"""Replay the two audited monitor images on the current EM interpreter.

Prepare workflow inputs on a host with both EM libraries
    python3 tests/external-em/monitor.py --prepare .obj/staging > inputs.json
    gh workflow run win32-runtime-check.yml --json < inputs.json

Run locally with --runner PATH and the JSON object on standard input.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / "doc/audit/2026-12-28/windows-monitor-calls.json"
MODELS = ("em22", "em44")


def verify(images):
    expected = json.loads(AUDIT.read_text())["guestSha256"]
    for model in MODELS:
        if hashlib.sha256(images[model]).hexdigest() != expected[model]:
            raise ValueError(f"{model} image differs from {AUDIT.name}")


def prepare(stage, work):
    images = {}
    for model in MODELS:
        image = work / (model + ".eout")
        subprocess.run([stage / "bin/ack", "-m" + model, Path(__file__).with_name("monitor-host.c").resolve(),
                        "-o", image], cwd=work, env=dict(os.environ, ACKDIR=str(stage)),
                       check=True, stdout=sys.stderr, timeout=60)
        images[model] = image.read_bytes()
    verify(images)
    print(json.dumps({key: base64.b64encode(value).decode("ascii") for key, value in images.items()}))


def replay(runner, work, inputs):
    images = {key: base64.b64decode(inputs[key], validate=True) for key in MODELS}
    verify(images)
    # The EM22 guest has a small stack. Keep the workflow image payloads
    # and unrelated runner environment out of the guest.
    env = {"SystemRoot": os.environ["SystemRoot"]} if os.name == "nt" else {}
    print("interpreter", hashlib.sha256(runner.read_bytes()).hexdigest())
    for model in MODELS:
        image = work / (model + ".eout")
        image.write_bytes(images[model])
        for clock, status, output in (("123456", 0, b"monitor controls passed\n"), ("124456", 1, b"")):
            command = [runner, "-T" + clock, image.name]
            if os.name == "nt":
                command.append("windows")
            result = subprocess.run(command, cwd=work, env=env, capture_output=True, timeout=15)
            if result.returncode != status or result.stdout != output or result.stderr:
                raise RuntimeError(f"{model} clock {clock}: {result}")
        print(model, hashlib.sha256(images[model]).hexdigest(), "monitor and clock refusal passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", type=Path)
    mode.add_argument("--runner", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        if args.prepare:
            prepare(args.prepare.resolve(), work)
        else:
            replay(args.runner.resolve(), work, json.load(sys.stdin))


if __name__ == "__main__":
    main()
