#!/usr/bin/env python3
"""Unit and live checks for the external-EM ingress contract (doc/EXTERNAL-EM.md).

Unit checks exercise scripts/external-em.py without any toolchain. Live checks
build the language-neutral fixture through the real ACK driver for the EM44
interpreter and for native linux386, execute both, and require exact output
and exit status. Negative controls keep ACK's own model/header refusals and
record the runtime-less hazard that the driver exists to prevent.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("external_em", ROOT / "scripts/external-em.py")
external_em = importlib.util.module_from_spec(spec)
spec.loader.exec_module(external_em)
FIXTURE = HERE / "program.e"
EXPECTED_STDOUT = (HERE / "program.stdout").read_bytes()
EXPECTED_EXIT = 42


class Unit(unittest.TestCase):
    def test_header(self):
        self.assertEqual(external_em.read_header(b"# producer note\n mes 2,4,4\n exp $main\n"), (4, 4))
        for bad in (b"", b" exp $main\n mes 2,4,4\n", b" mes 3,4,4\n"):
            with self.assertRaises(external_em.ExternalEMError):
                external_em.read_header(bad)

    def test_request(self):
        data = FIXTURE.read_bytes()
        self.assertEqual(external_em.validate_request("em44", "c", "em44", "p.e", data), ["-mem44", "-.c"])
        self.assertEqual(external_em.validate_request("em44", "c", "linux386", "p.k"), ["-mlinux386", "-.c"])
        refused = [("em22", "c", "em44", "p.e", data),            # unqualified model
                   ("em44", None, "em44", "p.e", data),           # runtime is mandatory
                   ("em44", "pascal", "em44", "p.e", data),       # unqualified runtime
                   ("em44", "c", "pc86", "p.e", data),            # 16-bit native target
                   ("em44", "c", "em44", "p.c", data),            # not EM
                   ("em44", "c", "em44", "p.e", data.replace(b"mes 2,4,4", b"mes 2,2,2", 1))]
        for args in refused:
            with self.subTest(args=args[:4]), self.assertRaises(external_em.ExternalEMError):
                external_em.validate_request(*args)

    def test_eout(self):
        header = bytearray(32)
        header[0:2] = (0x0EAD).to_bytes(2, "little")
        header[8:12] = (4).to_bytes(2, "little") + (4).to_bytes(2, "little")
        self.assertEqual(external_em.check_eout(bytes(header), "em44")["word"], 4)
        header[8:10] = (2).to_bytes(2, "little")
        with self.assertRaises(external_em.ExternalEMError):
            external_em.check_eout(bytes(header), "em44")
        with self.assertRaises(external_em.ExternalEMError):
            external_em.check_eout(b"\x7fELF" + bytes(28), "em44")


def live(args, report):
    staging = args.staging.resolve()
    ack, interpreter = staging / "bin/ack", staging / "lib/ack/em_int"
    work = args.output.resolve() / "work"
    work.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ACKDIR=str(staging))
    failures = []

    def run(argv, **kwargs):
        result = subprocess.run([str(x) for x in argv], cwd=work, env=env, capture_output=True,
                                timeout=60, **kwargs)
        report["commands"].append({"argv": [str(x) for x in argv], "exit": result.returncode,
                                   "stdout": result.stdout.decode(errors="replace"),
                                   "stderr": result.stderr.decode(errors="replace")[-2000:]})
        return result

    def expect(name, ok, detail=""):
        report["cases"].append({"name": name, "pass": bool(ok), "detail": detail})
        if not ok:
            failures.append(name)

    runners = {"em44": [interpreter], "linux386": [args.runner] if args.runner else []}
    for target in ("em44", "linux386"):
        for optimize in (False, True):
            name = "%s-%s" % (target, "O" if optimize else "O0")
            image = work / (name + ".out")
            try:
                report["commands"].append({"argv": external_em.build(
                    ack, "em44", "c", target, FIXTURE, image, optimize, env)})
            except external_em.ExternalEMError as error:
                expect(name + "-build", False, str(error))
                continue
            result = run(runners[target] + [image])
            expect(name, result.returncode == EXPECTED_EXIT and result.stdout == EXPECTED_STDOUT,
                   "exit %d" % result.returncode)

    digests = set()
    for attempt in range(2):
        encoded = work / "program.k"
        encoded.unlink(missing_ok=True)
        (work / "program.e").write_bytes(FIXTURE.read_bytes())
        run([ack, "-mem44", "-c.k", "program.e"])
        digests.add(hashlib.sha256(encoded.read_bytes()).hexdigest() if encoded.exists() else None)
    expect("compact-encoding-deterministic", len(digests) == 1 and None not in digests, sorted(map(str, digests)))
    from_compact = work / "from-k.out"
    external_em.build(ack, "em44", "c", "em44", work / "program.k", from_compact, False, env)
    result = run([interpreter, from_compact])
    expect("compact-module-executes", result.returncode == EXPECTED_EXIT and result.stdout == EXPECTED_STDOUT)

    # Negative controls: ACK's own refusals stay in force.
    wrong_model = work / "em22-header.e"
    wrong_model.write_bytes(FIXTURE.read_bytes().replace(b"mes 2,4,4", b"mes 2,2,2", 1))
    result = run([ack, "-mem44", "-.c", wrong_model, "-o", work / "em22-header.out"])
    expect("ack-refuses-model-mismatch", result.returncode != 0 and b"word size" in result.stderr)
    headless = work / "headless.e"
    headless.write_bytes(FIXTURE.read_bytes().split(b"\n", 1)[1])
    result = run([ack, "-mem44", "-.c", headless, "-o", work / "headless.out"])
    expect("ack-refuses-missing-header", result.returncode != 0 and b"mes 2" in result.stderr)
    # The hazard: without a runtime, ACK links anyway and the status is lost.
    bare = work / "no-runtime.out"
    run([ack, "-mem44", FIXTURE, "-o", bare])
    result = run([interpreter, bare])
    expect("runtime-less-link-loses-status", result.returncode != EXPECTED_EXIT,
           "observed exit %d" % result.returncode)
    with_driver = run([sys.executable, ROOT / "scripts/external-em.py", "--ack", ack, "--model", "em44",
                       "--runtime", "c", "-o", work / "driver.out", FIXTURE])
    expect("driver-cli-builds", with_driver.returncode == 0 and run([interpreter, work / "driver.out"]).returncode
           == EXPECTED_EXIT)
    stray = sorted(path.name for path in ROOT.iterdir() if path.suffix in (".k", ".m", ".o"))
    expect("no-intermediates-in-source-tree", not stray, stray)
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--staging", type=Path, help="ACK staging tree with em44, linux386 and em_int")
    parser.add_argument("--runner", type=Path, help="linux386 runner, e.g. qemu-i386")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"fixture": str(FIXTURE.relative_to(ROOT)),
              "fixtureSha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
              "cases": [], "commands": []}
    unit = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Unit))
    report["unit"] = {"run": unit.testsRun, "failures": len(unit.failures) + len(unit.errors)}
    failures = [] if unit.wasSuccessful() else ["unit"]
    if args.staging:
        failures += live(args, report)
    report["failures"] = failures
    (args.output / "report.json").write_text(json.dumps(report, indent=1) + "\n")
    for case in report["cases"]:
        print("%s %s %s" % ("PASS" if case["pass"] else "FAIL", case["name"], case["detail"]))
    print("external-em: %d unit, %d live, %d failed" % (unit.testsRun, len(report["cases"]), len(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
