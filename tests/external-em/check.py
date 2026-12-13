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
import re
import select
import time
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("external_em", ROOT / "scripts/external-em.py")
external_em = importlib.util.module_from_spec(spec)
spec.loader.exec_module(external_em)
dos_spec = importlib.util.spec_from_file_location("dos_execution", ROOT / "scripts/dos_execution.py")
dos_execution = importlib.util.module_from_spec(dos_spec)
dos_spec.loader.exec_module(dos_execution)
FIXTURE = HERE / "program.e"
EXPECTED_STDOUT = (HERE / "program.stdout").read_bytes()
EXPECTED_EXIT = 42
# model -> (fixture, expected stdout); each fixture's main returns 42.
# pc86 boots from a floppy image and ends in a terminal loop: the runner
# requires the exact boot banner and halt marker, then stops the emulator.
PC86_BANNER = re.compile(rb"\AACKBOOT\n\r\.*\n\rRunning\.\n\r")
PC86_HALT = b"\n\rHalted.\n\r"


def run_pc86(emulator, image, cwd, timeout=60):
    """Return the program's console bytes, or None without banner and halt."""
    process = subprocess.Popen([str(emulator), str(image)], cwd=cwd, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    output, deadline = b"", time.monotonic() + timeout
    try:
        while PC86_HALT not in output and time.monotonic() < deadline:
            if select.select([process.stdout], [], [], 0.2)[0]:
                chunk = process.stdout.read1(4096)
                if not chunk:
                    break
                output += chunk
    finally:
        if process.poll() is None:
            process.kill()
        process.communicate()
    banner = PC86_BANNER.match(output)
    if not banner or not output.endswith(PC86_HALT):
        return None, output
    return output[banner.end():-len(PC86_HALT)], output


FIXTURES = {
    "em44": (FIXTURE, EXPECTED_STDOUT),
    "em22": (HERE / "program22.e", (HERE / "program22.stdout").read_bytes()),
}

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
        data22 = FIXTURES["em22"][0].read_bytes()
        self.assertEqual(external_em.validate_request("em22", "c", "pc86", "p.e", data22), ["-mpc86", "-.c"])
        self.assertEqual(external_em.validate_request("em22", "c", "msdos86", "p.e", data22),
                         ["-mmsdos86", "-.c"])
        self.assertEqual(external_em.validate_request("em22", "c", "em22", "p.e", data22), ["-mem22", "-.c"])
        self.assertEqual(external_em.validate_request("em22", "c", "cpm", "p.e", data22), ["-mcpm", "-.c"])
        refused = [("em24", "c", "em24", "p.e", data),            # unqualified model
                   ("em22", "c", "em44", "p.e", data22),          # EM44 target for EM22
                   ("em44", "c", "cpm", "p.e", data),             # 16-bit target for EM44
                   ("em44", "c", "pc86", "p.e", data),            # 16-bit target for EM44
                   ("em44", "c", "msdos86", "p.e", data),         # 16-bit target for EM44
                   ("em22", "c", "em22", "p.e", data),            # EM44 module as EM22
                   ("em44", None, "em44", "p.e", data),           # runtime is mandatory
                   ("em44", "pascal", "em44", "p.e", data),       # unqualified runtime
                   ("em44", "c", "pc86", "p.e", data),            # 16-bit native target
                   ("em44", "c", "em44", "p.c", data),            # not EM
                   ("em44", "c", "em44", "p.e", data.replace(b"mes 2,4,4", b"mes 2,2,2", 1))]
        for args in refused:
            with self.subTest(args=args[:4]), self.assertRaises(external_em.ExternalEMError):
                external_em.validate_request(*args)

    def test_multi_input_refusals_preserve_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            output = folder / "result"
            output.write_bytes(b"previous output")
            em = folder / "alpha.e"
            em.write_bytes(FIXTURE.read_bytes())
            alias = folder / "alias.k"
            os.link(output, alias)
            wrong = HERE / "program22.e"
            cases = [
                ([], "at least one EM"),
                ([HERE / "mixed_c.c"], "at least one EM"),
                ([em, wrong], "word/pointer"),
                ([em, folder / "alpha.c"], "distinct basenames"),
                ([em, folder / "subdir" / "alpha.k"], "distinct basenames"),
                ([em, folder / "helper.p"], "entrypoints must"),
                ([folder / "-flag.c", em], "hyphen"),
                ([em, alias], "distinct from every input"),
            ]
            with mock.patch.object(external_em.subprocess, "run") as invoke:
                for sources, message in cases:
                    with self.subTest(sources=sources), self.assertRaisesRegex(external_em.ExternalEMError, message):
                        external_em.build(sys.executable, "em44", "c", "em44", sources, output)
                with self.assertRaisesRegex(external_em.ExternalEMError, "distinct from every input"):
                    external_em.build(sys.executable, "em44", "c", "em44", source=em, output=em)
                invoke.assert_not_called()
            self.assertEqual(output.read_bytes(), b"previous output")
            self.assertEqual(em.read_bytes(), FIXTURE.read_bytes())

    def test_failed_build_leaves_prior_output_and_intermediates(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            output = folder / "result"
            intermediate = folder / (FIXTURE.stem + ".o")
            output.write_bytes(b"published")
            intermediate.write_bytes(b"unrelated")
            for status in (0, 1):
                def failed_link(command, cwd, **kwargs):
                    self.assertNotEqual(Path(cwd), folder)
                    (Path(cwd) / intermediate.name).write_bytes(b"scratch")
                    Path(command[-1]).write_bytes(b"incomplete")
                    return subprocess.CompletedProcess(command, status, stderr=b"link error")
                with self.subTest(status=status), mock.patch.object(external_em.subprocess, "run", failed_link):
                    with self.assertRaises(external_em.ExternalEMError):
                        external_em.build(sys.executable, "em44", "c", "em44", FIXTURE, output)
                    self.assertEqual(output.read_bytes(), b"published")
                    self.assertEqual(intermediate.read_bytes(), b"unrelated")
                    self.assertEqual(set(folder.iterdir()), {output, intermediate})

    def test_intermediate_names_follow_the_output_filesystem(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "src").mkdir()
            (folder / "lib").mkdir()
            output = folder / "program.img"
            image = bytes(510) + b"\x55\xaa\x90"

            def link(command, cwd, **kwargs):
                self.assertEqual(list(Path(cwd).iterdir()), [])
                self.assertEqual(command[-4:-2], [str(em), str(c)])
                Path(command[-1]).write_bytes(image)
                return subprocess.CompletedProcess(command, 0)

            for first, second in [("Helper", "helper"), ("caf\u00e9", "cafe\u0301")]:
                em = folder / "src" / (first + ".e")
                c = folder / "lib" / (second + ".c")
                em.write_bytes(FIXTURES["em22"][0].read_bytes())
                c.touch()
                probe = folder / (first + ".o")
                probe.touch()
                aliases = (folder / (second + ".o")).exists()
                probe.unlink()
                with self.subTest(first=first, second=second), mock.patch.object(
                        external_em.subprocess, "run", side_effect=link) as invoke:
                    if aliases:
                        with self.assertRaisesRegex(external_em.ExternalEMError, "collide"):
                            external_em.build(sys.executable, "em22", "c", "pc86", [em, c], output)
                        invoke.assert_not_called()
                    else:
                        external_em.build(sys.executable, "em22", "c", "pc86", [em, c], output)
                        self.assertEqual(output.read_bytes(), image)
                        invoke.assert_called_once()

    def test_driver_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            executable = Path(temporary) / "ack"
            executable.touch(mode=0o755)
            self.assertEqual(external_em.driver_path("ack", {"PATH": temporary}), executable)
            self.assertEqual(external_em.driver_path("subdir/ack", {"PATH": temporary}), Path.cwd() / "subdir/ack")
            self.assertEqual(external_em.driver_path("./ack", {"PATH": temporary}), Path.cwd() / "ack")

    def test_eout(self):
        header = bytearray(32)
        header[0:2] = (0x0EAD).to_bytes(2, "little")
        header[8:12] = (4).to_bytes(2, "little") + (4).to_bytes(2, "little")
        self.assertEqual(external_em.check_eout(bytes(header), "em44")["word"], 4)
        header[8:10] = (2).to_bytes(2, "little")
        with self.assertRaises(external_em.ExternalEMError):
            external_em.check_eout(bytes(header), "em44")
        with self.assertRaises(external_em.ExternalEMError):
            external_em.check_eout(bytes(header), "em22")
        with self.assertRaises(external_em.ExternalEMError):
            external_em.check_eout(b"\x7fELF" + bytes(28), "em44")

    def test_exit_status_scope(self):
        targets = {t for _, _, ts in external_em.MODELS.values() for t in ts}
        self.assertEqual(set(external_em.EXIT_STATUS), targets)
        self.assertEqual(set(external_em.NEWLINE), targets)
        self.assertFalse(external_em.EXIT_STATUS["cpm"])
        self.assertFalse(external_em.EXIT_STATUS["pc86"])

    def test_dos_termination_word(self):
        executed = {"exitCode": 0, "timedOut": False}
        files = {"STDOUT.TXT": b"ok\r\n", "STDERR.TXT": b"", "RESULT.BIN": b"\x2a\x00"}
        self.assertEqual(dos_execution.evaluate_dos_result(executed, files, "ok\n",
                                                           expected_exit=42)["status"], "passed")
        # The default stays exit 0, and an abnormal termination type is refused.
        self.assertEqual(dos_execution.evaluate_dos_result(executed, files, "ok\n")["status"], "failed")
        files["RESULT.BIN"] = b"\x2a\x02"
        self.assertEqual(dos_execution.evaluate_dos_result(executed, files, "ok\n",
                                                           expected_exit=42)["status"], "failed")

    def test_pc86_image_and_framing(self):
        sector = bytearray(512)
        sector[510:512] = b"\x55\xaa"
        self.assertEqual(external_em.check_pc86(bytes(sector) + b"\x90")["bytes"], 513)
        for bad in (bytes(sector), bytes(512) + b"\x90", bytes(sector) + bytes(0x10001)):
            with self.assertRaises(external_em.ExternalEMError):
                external_em.check_pc86(bad)
        self.assertEqual(external_em.check_dos_com(b"\xb4\x4c\xcd\x21")["bytes"], 4)
        for bad in (b"", b"MZ" + bytes(30), bytes(0xFF01)):
            with self.assertRaises(external_em.ExternalEMError):
                external_em.check_dos_com(bad)
        self.assertIsNotNone(PC86_BANNER.match(b"ACKBOOT\n\r...\n\rRunning.\n\rx"))
        self.assertIsNone(PC86_BANNER.match(b"x ACKBOOT\n\r...\n\rRunning.\n\r"))


def live(args, report):
    staging = args.staging.resolve()
    ack, interpreter = staging / "bin/ack", staging / "lib/ack/em_int"
    work = args.output.resolve() / "work"
    work.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ACKDIR=str(staging))
    failures = []

    def run(argv, **kwargs):
        result = subprocess.run([str(x) for x in argv], cwd=work, env=kwargs.pop("env", env), capture_output=True,
                                timeout=60, **kwargs)
        report["commands"].append({"argv": [str(x) for x in argv], "exit": result.returncode,
                                   "stdout": result.stdout.decode(errors="replace"),
                                   "stderr": result.stderr.decode(errors="replace")[-2000:]})
        return result

    def expect(name, ok, detail=""):
        report["cases"].append({"name": name, "pass": bool(ok), "detail": detail})
        if not ok:
            failures.append(name)

    runners = {"em44": [interpreter], "em22": [interpreter],
               "linux386": [args.runner] if args.runner else [],
               "cpm": [args.cpm_emu.resolve()] if args.cpm_emu else None,
               "pc86": [args.pc86_emu.resolve()] if args.pc86_emu else None,
               "msdos86": [args.dosbox] if args.dosbox else None}
    dos_runner = None
    if args.dosbox:
        # DOS execution uses the shared INT 21h launcher (scripts/dos_execution.py):
        # exact stdout, empty stderr and the actual DOS termination word.
        dos_runner = dos_execution.prepare_dos86_runner(ack, args.dosbox, "dosbox-x",
                                                        args.output.resolve() / "dos-runner", 60)
    cli_env = dict(env, ACKDIR=os.path.relpath(staging, work))
    cli = [sys.executable, ROOT / "scripts/external-em.py", "--ack", os.path.relpath(ack, work),
           "--runtime", "c"]
    mixed_stdout = (HERE / "mixed.stdout").read_bytes()
    # The wrapper builds in a private directory, but the native driver resolves
    # its temporary-directory setting relative to the original invocation.
    temp_variables = ("TMPDIR", "TMP", "temp", "TEMP")
    (work / "caller-tmp").mkdir(exist_ok=True)
    for index, variable in enumerate(temp_variables):
        temp_env = dict(cli_env)
        for position, key in enumerate(temp_variables):
            temp_env[key] = "" if position < index else "missing-tmp"
        temp_env[variable] = "caller-tmp"
        image = work / ("relative-" + variable + ".out")
        linked = run([*cli, "--model", "em44", "-o", image, HERE / "mixed44.e", HERE / "mixed_c.c"],
                     env=temp_env)
        executed = run([interpreter, image]) if linked.returncode == 0 else None
        expect("caller-relative-" + variable, executed is not None and executed.returncode == EXPECTED_EXIT
               and executed.stdout == mixed_stdout and not executed.stderr,
               linked.stderr.decode(errors="replace"))
    for model, (fixture, fixture_stdout) in FIXTURES.items():
        em_source = HERE / ("mixed%s.e" % model[2:])
        c_source = HERE / "mixed_c.c"
        programs = [("", [fixture], fixture_stdout), ("mixed-em-first-", [em_source, c_source], mixed_stdout),
                    ("mixed-c-first-", [c_source, em_source], mixed_stdout)]
        # Keep the encoded inputs outside the raw driver's intermediate directory.
        module_dir = work / (model + "-inputs")
        module_dir.mkdir(exist_ok=True)
        for suffix in (".k", ".m"):
            encoded = module_dir / (em_source.stem + suffix)
            encoded.unlink(missing_ok=True)
            optimize_stage = ["-O"] if suffix == ".m" else []
            result = run([ack, "-m" + model, *optimize_stage, "-c" + suffix, em_source, "-o", encoded])
            built = result.returncode == 0 and encoded.is_file()
            expect(model + "-emit-mixed" + suffix, built)
            if built:
                programs.append(("mixed" + suffix + "-", [encoded, c_source], mixed_stdout))

        # The new main and the callback are separate EM modules. The C module
        # supplies twice(), which must resolve its call back into the second EM.
        word = external_em.MODELS[model][0]
        main = work / (model + "-main.e")
        callback = work / (model + "-callback.e")
        main.write_text(f" mes 2,{word},{word}\n exp $main\n pro $main,0\n loc 20\n"
                        f" cal $twice\n asp {word}\n lfr {word}\n ret {word}\n end 0\n")
        callback.write_text(f" mes 2,{word},{word}\n exp $from_em\n pro $from_em,0\n"
                            f" lol 0\n loc 1\n adi {word}\n ret {word}\n end 0\n")
        programs.append(("mixed-two-em-", [main, c_source, callback], b""))
        for target in external_em.MODELS[model][2]:
            if runners[target] is None:
                expect(target + "-runner", False, "no runner given for " + target)
                continue
            for optimize in (False, True):
                flags = ["-O"] if optimize else []
                for label, sources, stdout in programs:
                    name = "%s%s-%s" % (label, target, "O" if optimize else "O0")
                    image = work / (name + ".out")
                    result = run([*cli, "--model", model, "--target", target, *flags, "-o", image, *sources], env=cli_env)
                    if result.returncode != 0:
                        expect(name + "-build", False, result.stderr.decode(errors="replace"))
                        continue
                    if label:
                        oracle = work / (name + "-native.out")
                        result = run([ack, "-m" + target, "-.c", *flags, *sources, "-o", oracle])
                        expect(name + "-same-order-native-bytes",
                               result.returncode == 0 and image.read_bytes() == oracle.read_bytes())
                    expected = stdout.replace(b"\n", external_em.NEWLINE[target])
                    if target == "msdos86":
                        executed = dos_execution.execute_dos86_artifact(
                            image, stdout.decode(), dos_runner, work / (name + "-dos"), 60, EXPECTED_EXIT)
                        report["commands"].append({"argv": executed.get("command"), "dos": {
                            key: executed.get(key) for key in ("status", "errors", "stdoutHex", "dosResultHex")}})
                        expected_crlf = stdout.replace(b"\n", external_em.NEWLINE[target]).hex()
                        expect(name, executed["status"] == "passed" and executed["stdoutHex"] == expected_crlf,
                               "DOS result %s" % executed.get("dosResultHex"))
                        continue
                    if target == "pc86":
                        body, raw = run_pc86(runners[target][0], image, work)
                        report["commands"].append({"argv": [str(runners[target][0]), str(image)],
                                                   "stdout": raw.decode(errors="replace")})
                        expect(name, body == expected, "framed" if body is not None else "no banner/halt")
                        continue
                    result = run(runners[target] + [image])
                    expected_status = EXPECTED_EXIT if external_em.EXIT_STATUS[target] else 0
                    expect(name, result.returncode == expected_status and result.stdout == expected
                           and not result.stderr, "exit %d" % result.returncode)

    for model, (fixture, stdout) in FIXTURES.items():
        digests = set()
        for attempt in range(2):
            encoded = work / (model + ".k")
            encoded.unlink(missing_ok=True)
            (work / (model + ".e")).write_bytes(fixture.read_bytes())
            run([ack, "-m" + model, "-c.k", model + ".e"])
            digests.add(hashlib.sha256(encoded.read_bytes()).hexdigest() if encoded.exists() else None)
        expect(model + "-compact-encoding-deterministic", len(digests) == 1 and None not in digests,
               sorted(map(str, digests)))
        from_compact = work / (model + "-from-k.out")
        try:
            external_em.build(ack, model, "c", model, work / (model + ".k"), from_compact, False, env)
            result = run([interpreter, from_compact])
            ok = result.returncode == EXPECTED_EXIT and result.stdout == stdout
        except external_em.ExternalEMError as error:
            ok = False
        expect(model + "-compact-module-executes", ok)

    # Negative controls: ACK's own refusals stay in force.
    wrong_model = work / "em22-header.e"
    wrong_model.write_bytes(FIXTURE.read_bytes().replace(b"mes 2,4,4", b"mes 2,2,2", 1))
    result = run([ack, "-mem44", "-.c", wrong_model, "-o", work / "em22-header.out"])
    expect("ack-refuses-model-mismatch", result.returncode != 0 and b"word size" in result.stderr)
    result = run([ack, "-mem22", "-.c", FIXTURE, "-o", work / "em44-on-em22.out"])
    expect("ack-refuses-em44-module-on-em22", result.returncode != 0 and b"word size" in result.stderr)
    headless = work / "headless.e"
    headless.write_bytes(FIXTURE.read_bytes().split(b"\n", 1)[1])
    result = run([ack, "-mem44", "-.c", headless, "-o", work / "headless.out"])
    expect("ack-refuses-missing-header", result.returncode != 0 and b"mes 2" in result.stderr)
    # A C main without its startup is not an EM program.
    bare = work / "no-runtime.out"
    bare.unlink(missing_ok=True)
    result = run([ack, "-mem44", FIXTURE, "-o", bare])
    expect("runtime-less-link-refused", result.returncode == 1 and not bare.exists()
           and not result.stdout and result.stderr == b"Unresolved references\n  Procedures:\n    _m_a_i_n\n  Data:\n",
           "exit %d, stderr %r" % (result.returncode, result.stderr))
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
    parser.add_argument("--cpm-emu", type=Path, help="CP/M runner, e.g. ACK's plat/cpm/emu")
    parser.add_argument("--pc86-emu", type=Path, help="pc86 floppy-image runner, e.g. ACK's plat/pc86/emu")
    parser.add_argument("--dosbox", type=Path, help="pinned DOSBox-X for msdos86 (scripts/fetch-dos-test-deps.py)")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"fixtures": {model: {"path": str(path.relative_to(ROOT)),
                                   "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                           for model, (path, _) in FIXTURES.items()},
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
