#!/usr/bin/env python3
"""Bound the historical A68 bootstrap without advertising a language route.

Builds CPEM (a specialized Pascal compiler), executes a Pascal control through
it, and builds/runs the first actual A68 initialization executable. Records
the unadapted/partly adapted negative controls and probes the next cmpdum step.
It does not build the complete Algol 68 compiler or its target runtime.

Requires a native ACK staging tree, its generated em_data headers, qemu-i386
(or a compatible Linux i386 executable runner), and the native em22 runner.
All generated files remain below --workdir. No source or staging files change.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[1]
BASE = "101 2 103 104 105 111 122 123 24 125 32 133 41 42 150 151 152 153 154 155 161 112 13 119"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ackdir", type=Path, required=True)
    parser.add_argument("--em-headers", type=Path, required=True,
                        help="directory containing generated em_spec.h/em_mnem.h/em_pseu.h")
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--emvm", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, required=True)
    args = parser.parse_args()
    for name in ("ackdir", "em_headers", "runner", "emvm", "workdir"):
        setattr(args, name, getattr(args, name).resolve())
    out = args.workdir
    out.mkdir(parents=True, exist_ok=True)
    inc = out / "include"
    inc.mkdir(exist_ok=True)
    env = os.environ.copy()
    env["ACKDIR"] = str(args.ackdir)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    ack = args.ackdir / "bin/ack"
    records = []
    source_hashes = {}

    def source(path):
        path = ROOT / path
        source_hashes[str(path.relative_to(ROOT))] = sha(path)
        return path.read_bytes()

    def run(label, command, stdin=None, stdout_file=None, must_succeed=True):
        command = [str(x) for x in command]
        record = {"step": label, "argv": command}
        try:
            result = subprocess.run(command, input=stdin, cwd=out, env=env,
                                    capture_output=True, timeout=30)
            record.update(returncode=result.returncode,
                          stderr=result.stderr.decode(errors="replace"))
            if stdout_file:
                stdout_file.write_bytes(result.stdout)
                record.update(stdoutFile=stdout_file.name,
                              stdoutSha256=sha(stdout_file), stdoutBytes=len(result.stdout))
            else:
                record["stdout"] = result.stdout.decode(errors="replace")
        except subprocess.TimeoutExpired as error:
            record.update(timeoutSeconds=30,
                          stdout=(error.stdout or b"").decode(errors="replace"),
                          stderr=(error.stderr or b"").decode(errors="replace"))
            records.append(record)
            raise RuntimeError(label + " timed out") from error
        records.append(record)
        if must_succeed and result.returncode:
            raise RuntimeError(label + " failed; inspect qualification.json")
        return result

    def tailor(name, flags):
        source("lang/a68s/aem/" + name)
        error_file = out / (name + ".tailor.err")
        result = run("tailor " + name, [args.runner, out / "tailor",
                     ROOT / "lang/a68s/aem" / name, error_file],
                     (BASE + " " + flags + " 300\n").encode(),
                     out / ("tailored-" + name))
        if error_file.read_bytes():
            raise RuntimeError("tailor diagnostics: " + error_file.read_text())
        return result.stdout

    def emit(name, data, options="", allow_failure=False):
        (out / (name + ".p")).write_bytes(data)
        error_file = out / (name + ".err")
        # Address, real, file header, file buffer, maximum set, integer set,
        # word, integer and long sizes; then source name and option lines.
        # A non-comma terminator is required after each CPEM option list.
        control = "4\n8\n28\n1024\n32\n4\n4\n4\n4\n" + name + ".p\n" + options
        error_file.write_text(control)
        result = run("cpem emit " + name, [args.runner, out / "cpem-linux386",
                     out / (name + ".k"), error_file], data,
                     must_succeed=not allow_failure)
        records[-1].update(control=control, diagnostics=error_file.read_text(),
                           sourceBytes=len(data), compactEmBytes=(out / (name + ".k")).stat().st_size)
        if not allow_failure and error_file.read_bytes():
            raise RuntimeError("CPEM diagnostics for " + name)
        return result.returncode == 0 and not error_file.read_bytes()

    def adapt(name, startup=True):
        # Resolve static EXC operations before textual decoding. Decoding and
        # re-encoding an unoptimized multi-argument CON changes line counts.
        run("optimize " + name, [args.ackdir / "lib/ack/em_opt", "-m10",
             out / (name + ".k")], stdout_file=out / (name + ".m"))
        result = run("decode " + name, [args.ackdir / "lib/ack/em_decode",
                     out / (name + ".m")], stdout_file=out / (name + "-opt.e"))
        data = result.stdout.replace(b"$m_a_i_n", b"$_m_a_i_n")
        if startup:
            data = data.replace(b"$_ini", b"$_c68ini")
        path = out / (name + ("-adapted.e" if startup else "-entry-only.e"))
        path.write_bytes(data)
        return path

    def link(label, name, inputs, object_only=False, allow_failure=False):
        command = [ack, "-mlinux386", "-O1", "-.p",
                   "-I" + str(ROOT / "lang/pc/include"), "-I" + str(ROOT / "h")]
        if object_only:
            command.append("-c.o")
        return run(label, command + ["-o", out / name] + inputs,
                   must_succeed=not allow_failure)

    summary = {"scope": "specialized Pascal bootstrap and first A68 initialization only",
               "completeAlgol68Route": False}
    try:
        source("scripts/probe-a68-bootstrap.py")
        for header in ("em_mes.h", "em_reg.h"):
            source("h/" + header)
        for header in ("pc.h", "pc_err.h", "pc_file.h", "pc_math.h"):
            source("lang/pc/include/" + header)
        for header in ("em_spec.h", "em_mnem.h", "em_pseu.h"):
            shutil.copyfile(args.em_headers / header, inc / header)
        (inc / "pc_size.h").write_bytes(source("tests/a68-bootstrap/pc_size.h"))
        data = source("lang/a68s/cpem/cpem.p")
        before = b"{$s+ : test conformancy to standard}"
        assert data.count(before) == 1
        (out / "cpem-bootstrap.p").write_bytes(data.replace(
            before, b"{$s- : keep existing assertion syntax during bootstrap}"))
        for platform in ("linux386", "em22"):
            run("build cpem " + platform, [ack, "-m" + platform, "-O1", "-P",
                 "-DSTANDARD=1", "-DCHL", "-I" + str(inc), "-I" + str(ROOT / "h"),
                 "-o", out / ("cpem-" + platform), out / "cpem-bootstrap.p"])
        source("lang/a68s/util/tailor.p")
        run("build tailor", [ack, "-mlinux386", "-O1", "-o", out / "tailor",
             ROOT / "lang/a68s/util/tailor.p"])
        adapter = ROOT / "tests/a68-bootstrap/ini-adapter.c"
        source("tests/a68-bootstrap/ini-adapter.c")
        hello = source("tests/a68-bootstrap/hello.p")
        emit("tiny", hello)
        unadapted = link("unadapted entry negative control", "tiny-unadapted",
                         [out / "tiny.k"], allow_failure=True)
        assert unadapted.returncode != 0 and b"__m_a_i_n" in unadapted.stderr
        link("entry-only link", "tiny-entry-only", [adapt("tiny", False)])
        entry_only = run("entry-only runtime negative control",
                         [args.runner, out / "tiny-entry-only"], must_succeed=False)
        assert entry_only.returncode != 0
        link("real startup adapter link", "tiny-adapted", [adapt("tiny"), adapter])
        result = run("real startup adapter execution", [args.runner, out / "tiny-adapted"])
        assert result.stdout == b"A68 bootstrap Pascal\n" and result.stderr == b""
        summary["pascalBootstrapExactOutput"] = result.stdout.decode()
        vm = run("current EM runner boundary", [args.emvm, out / "cpem-em22"],
                 hello, must_succeed=False)
        summary["existingEmRunnerExit"] = vm.returncode

        declarations = tailor("a68sdec.p", "70 171 172 73 174 175 176 177 178")
        units = {
            "a68-lx1": tailor("a68sdec.p", "70 71 172 73 174 175 176 177 178")
                + tailor("a68s1lx.p", "81 282 284 285 286")
                + source("lang/a68s/aem/dec_main.p"),
            "a68-init1": declarations + tailor("a68sint.p", "")
                + tailor("a68sdum.p", "83") + tailor("a68sin.p", "81 83 184"),
        }
        for name, data in units.items():
            emit(name, data, "e1.\n")
            link("native object " + name, name + ".o", [adapt(name)], object_only=True)
        for name in ("pcalls.e", "getaddr.e"):
            source("lang/a68s/aem/" + name)
        link("actual A68 init1 link", "a68-init1", [ROOT / "lang/a68s/aem/pcalls.e",
             out / "a68-init1.o", ROOT / "lang/a68s/aem/getaddr.e", out / "a68-lx1.o", adapter])
        run("actual A68 init1 execution", [args.runner, out / "a68-init1", "/dev/null",
             "/dev/null", out / "init1.lst", "/dev/null", out / "init1.dump"])
        summary["init1Listing"] = (out / "init1.lst").read_text()
        summary["init1DumpBytes"] = (out / "init1.dump").stat().st_size
        # The next historical step is deliberately measured, not assumed.
        comparator = tailor("cmpdum.p", "")
        summary["cmpdumCompilesUnchanged"] = emit("cmpdum", comparator, "e1.\n", True)
        summary["status"] = "bounded probe complete"
    except Exception as error:
        summary.update(status="probe failed", error=str(error))
        raise
    finally:
        tools = [ack, args.runner, args.emvm] + [args.ackdir / "lib/ack" / name
                for name in ("em_pc", "em_opt", "em_decode", "em_encode")]
        tools += [args.ackdir / "share/ack" / platform / name
                  for platform in ("linux386", "em22")
                  for name in ("libpascal.a", "libc.a", "libsys.a", "libend.a")]
        report = {"summary": summary, "sourcesSha256": source_hashes,
                  "toolsSha256": {str(path): sha(path) for path in tools},
                  "artifacts": {str(path.relative_to(out)): {"bytes": path.stat().st_size,
                                "sha256": sha(path)} for path in sorted(out.rglob("*"))
                                if path.is_file() and path.name != "qualification.json"},
                  "commands": records}
        (out / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
