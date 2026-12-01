#!/usr/bin/env python3
"""Measure the genuine 2/2 Algol bootstrap and the single-word REAL boundary.

This is a bounded restoration probe, not an installed language route. It uses
the existing full EM interpreter, actual CPEM and the historical tailoring
profiles. A small, explicit compiler heap replaces the 8 MiB bootstrap default
when linking 2/2 programs. No data or load image is relabeled from another ABI.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import resource

ROOT = Path(__file__).resolve().parents[1]
BASE = "101 2 103 104 105 111 122 123 24 125 32 133 41 42 150 151 152 153 154 155 161"
PROFILES = {"22": "12 113 119", "44": "112 13 119"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def header(path):
    data = Path(path).read_bytes()
    first = struct.unpack_from("<8H", data)
    if first[0] != 3757 or first[4:6] not in ((2, 2), (2, 4), (4, 4)):
        raise RuntimeError("invalid EM load header")
    second = struct.unpack_from("<6" + ("H" if first[5] == 2 else "I"), data, 16)
    return dict(zip(("textBytes", "dataDescriptors", "procedures", "entry", "lines", "dataBytes"), second)) | {
        "wordBytes": first[4], "pointerBytes": first[5], "fileBytes": len(data)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ackdir", type=Path, required=True)
    parser.add_argument("--frontend", type=Path, required=True,
                        help="complete EM44 bootstrap directory containing CPEM, tailor and headers")
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--heap-bytes", type=int, default=24576)
    args = parser.parse_args()
    for key in ("ackdir", "frontend", "runner", "workdir"):
        setattr(args, key, getattr(args, key).resolve())
    if not 1024 <= args.heap_bytes <= 32760 or args.heap_bytes % 4:
        parser.error("the 2/2 probe heap must be an aligned 1024..32760 bytes")
    out = args.workdir
    out.mkdir(parents=True, exist_ok=True)
    env = os.environ | {"ACKDIR": str(args.ackdir)}
    report = {"scope": "unadvertised Algol model feasibility", "sources": {}, "tools": {},
              "commands": [], "artifacts": {}, "heapBytes": args.heap_bytes, "findings": {}}

    def source(name):
        path = ROOT / name
        report["sources"][name] = sha(path)
        return path.read_bytes()

    def run(label, command, data=None, output=None, required=True, timeout=60):
        row = {"step": label, "argv": [str(x) for x in command]}
        report["commands"].append(row)
        try:
            result = subprocess.run(row["argv"], input=data, capture_output=True,
                                    cwd=out, env=env, timeout=timeout,
                                    preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (2**22, 2**22)))
        except subprocess.TimeoutExpired as error:
            row.update(timeoutSeconds=timeout, stdoutHex=(error.stdout or b"").hex(),
                       stderrHex=(error.stderr or b"").hex())
            if not required:
                return subprocess.CompletedProcess(row["argv"], 124, error.stdout or b"", error.stderr or b"")
            raise RuntimeError(label + " timed out") from error
        row.update(exit=result.returncode, stderr=result.stderr.decode(errors="replace"))
        if str(command[0]) == str(args.runner) and (out / "int.mess").exists():
            log = out / ("step%03d-int.mess" % len(report["commands"]))
            shutil.copyfile(out / "int.mess", log)
            row.update(interpreterLog=log.name, interpreterLogSha256=sha(log))
        if output:
            output.write_bytes(result.stdout)
            row.update(stdoutFile=output.name, stdoutSha256=sha(output))
        else:
            row["stdout"] = result.stdout.decode(errors="replace")
        if required and result.returncode:
            raise RuntimeError(label + " failed")
        return result

    def tailor(name, profile, flags):
        source("lang/a68s/aem/" + name)
        error = out / (profile + "-" + name + ".tailor.err")
        result = run("tailor " + profile + " " + name,
                     [args.runner, args.frontend / "tailor", ROOT / "lang/a68s/aem" / name, error],
                     (BASE + " " + PROFILES[profile] + " " + flags + " 300\n").encode())
        if error.read_bytes():
            raise RuntimeError("tailor diagnostics: " + error.read_text())
        return result.stdout

    def emit(name, data, sizes, compiler, required=True):
        pascal = out / (name + ".p")
        pascal.write_bytes(data)
        error = out / (name + ".err")
        control = "\n".join(map(str, sizes)) + "\n" + pascal.name + "\ne1.\n"
        error.write_text(control)
        compact = out / (name + ".k")
        result = run("emit " + name, [args.runner, compiler, compact, error], data,
                     required=False)
        report["commands"][-1].update(control=control, diagnostics=error.read_text(),
            sourceSha256=sha(pascal), compactBytes=compact.stat().st_size if compact.exists() else 0)
        okay = result.returncode == 0 and not error.read_bytes()
        if required and not okay:
            raise RuntimeError("CPEM rejected " + name)
        return okay

    def adapt(name, use_heap=False):
        optimized, decoded = out / (name + ".m"), out / (name + "-original.e")
        run("optimize " + name, [args.ackdir / "lib/ack/em_opt", "-m8", out / (name + ".k")],
            output=optimized)
        data = run("decode " + name, [args.ackdir / "lib/ack/em_decode", optimized], output=decoded).stdout
        data = data.replace(b"$m_a_i_n", b"$_m_a_i_n").replace(b"$_ini", b"$_c68ini")
        if use_heap:
            data = data.replace(b"$_new", b"$_c68new").replace(b"$_dis", b"$_c68dis")
        path = out / (name + ".e")
        path.write_bytes(data)
        return path

    ack = [args.ackdir / "bin/ack", "-mem22", "-O1", "-P",
           "-I" + str(ROOT / "lang/pc/include"), "-I" + str(ROOT / "h")]
    try:
        source("scripts/probe-a68-small-models.py")
        for tool in (args.runner, args.frontend / "tailor", args.frontend / "cpem-em44",
                     args.ackdir / "bin/ack", args.ackdir / "lib/ack/em_pc",
                     args.ackdir / "lib/ack/em_opt", args.ackdir / "lib/ack/em_ass"):
            report["tools"][str(tool)] = sha(tool)
        for name in ("libc.a", "libpascal.a", "libsys.a", "libend.a", "pascal.m"):
            path = args.ackdir / "share/ack/em22" / name
            report["tools"][str(path)] = sha(path)
        layout = out / "layout.c"
        layout.write_text('#include <stdio.h>\n#include <stddef.h>\n#include "pc_file.h"\n'
            'int main(void) { printf("%u %u %u %u %u\\n", (unsigned)sizeof(void *), '
            '(unsigned)sizeof(int), (unsigned)sizeof(long), (unsigned)sizeof(double), '
            '(unsigned)offsetof(struct file,bufadr)); return 0; }\n')
        run("compile EM22 layout", ack + ["-o", out / "layout", layout])
        result = run("execute EM22 layout", [args.runner, out / "layout"])
        measured = [int(x) for x in result.stdout.split()]
        if measured != [2, 2, 4, 8, 14]:
            raise RuntimeError("unexpected EM22 layout " + repr(measured))
        report["findings"]["layout22"] = measured
        sizes22 = [2, 8, measured[4], 1024, 32, 2, 2, 2, 4]

        cpem = source("lang/a68s/cpem/cpem.p")
        cpem = cpem.replace(b"{$s+ : test conformancy to standard}",
                            b"{$s- : keep existing assertion syntax during bootstrap}")
        (out / "cpem-bootstrap.p").write_bytes(cpem)
        run("compile genuine EM22 CPEM", ack + ["-DSTANDARD=1", "-DCHL",
            "-I" + str(args.frontend / "include"), "-o", out / "cpem-em22", out / "cpem-bootstrap.p"])
        report["findings"]["cpem22"] = header(out / "cpem-em22")
        emit("tiny22", source("tests/a68-bootstrap/hello.p"), sizes22, out / "cpem-em22")
        adapter = ROOT / "lang/a68s/liba68s/ini.c"
        source("lang/a68s/liba68s/ini.c")
        run("link CPEM EM22 hello", ack + ["-.p", "-o", out / "tiny22", adapt("tiny22"), adapter])
        result = run("execute CPEM EM22 hello", [args.runner, out / "tiny22"])
        if result.stdout != b"A68 bootstrap Pascal\n":
            raise RuntimeError("incorrect EM22 CPEM hello result")
        report["findings"]["cpem22HelloPassed"] = True

        # These are genuine historical source profiles. Undefined constants and
        # duplicate CASE labels are retained as diagnostic evidence.
        decl22 = tailor("a68sdec.p", "22", "70 171 172 73 174 175 76 77 78")
        ce22 = decl22 + tailor("a68s1int.p", "22", "182 183 184 185 186 87")
        ce22 += tailor("a68s1ce.p", "22", "87")
        report["findings"]["emitter22Compiled"] = emit("emitter22", ce22, sizes22,
                                                        args.frontend / "cpem-em44", False)
        decl44 = tailor("a68sdec.p", "44", "70 171 172 73 174 175 76 77 78")
        if decl44.count(b"SZREAL=8;") != 1:
            raise RuntimeError("unexpected 4/4 target REAL declaration")
        ce4 = decl44.replace(b"SZREAL=8;", b"SZREAL=4;")
        ce4 += tailor("a68s1int.p", "44", "182 183 184 185 186 87")
        ce4 += tailor("a68s1ce.p", "44", "87")
        report["findings"]["singleWordRealEmitterCompiled"] = emit("emitter-real4", ce4,
            [4, 8, 28, 1024, 32, 4, 4, 4, 4], args.frontend / "cpem-em44", False)

        decl = tailor("a68sdec.p", "22", "70 171 172 73 174 175 176 177 178")
        units = {"lx1-22": tailor("a68sdec.p", "22", "70 71 172 73 174 175 176 177 178")
                    + tailor("a68s1lx.p", "22", "81 282 284 285 286")
                    + source("lang/a68s/aem/dec_main.p"),
                 "init1-22": decl + tailor("a68sint.p", "22", "")
                    + tailor("a68sdum.p", "22", "83") + tailor("a68sin.p", "22", "81 83 184")}
        objects = []
        for name, data in units.items():
            if not emit(name, data, sizes22, out / "cpem-em22", False):
                report["findings"].setdefault("cpem22HostFailures", []).append(name)
                for suffix in (".k", ".err"):
                    path = out / (name + suffix)
                    if path.exists():
                        path.rename(out / (name + "-host22" + suffix))
                # CPEM's size file is explicitly a target ABI description. A
                # larger host can emit genuine 2/2 EM without relabeling it.
                emit(name, data, sizes22, args.frontend / "cpem-em44")
            obj = out / (name + "-object.m")
            run("assemble " + name, ack + ["-.p", "-c.m", "-o", obj, adapt(name, True)])
            objects.append(obj)
        heap = ROOT / "lang/a68s/aem/heap.c"
        for path in ("lang/a68s/aem/heap.c", "lang/a68s/aem/pcalls.e", "lang/a68s/aem/getaddr.e"):
            source(path)
        run("link real EM22 initialization with bounded heap", ack + ["-.p",
            "-DACK_A68_HEAP_SIZE=" + str(args.heap_bytes), "-o", out / "init1-22",
            ROOT / "lang/a68s/aem/pcalls.e", *objects, ROOT / "lang/a68s/aem/getaddr.e", adapter, heap])
        report["findings"]["init1Load"] = header(out / "init1-22")
        result = run("execute real EM22 initialization", [args.runner, out / "init1-22",
                     "/dev/null", "/dev/null", out / "init1.lst", "/dev/null", out / "init1.dump"],
                     required=False)
        report["findings"]["init1Exit"] = result.returncode
        if (out / "init1.dump").exists():
            report["findings"]["init1DumpBytes"] = (out / "init1.dump").stat().st_size
        if result.returncode:
            raise RuntimeError("real EM22 initialization failed")
        report["findings"]["initialization22Passed"] = True
        raw = (out / "init1.dump").read_bytes()
        first = struct.unpack("<" + "h" * (len(raw) // 2), raw)
        report["findings"]["init1DumpHeader"] = first[:3]
        run("execute second real EM22 initialization", [args.runner, out / "init1-22", "/dev/null",
            ROOT / "lang/a68s/aem/Makefile", out / "init1-second.lst", "/dev/null", out / "init1-second.dump"])
        raw = (out / "init1-second.dump").read_bytes()
        second = struct.unpack("<" + "h" * (len(raw) // 2), raw)
        report["findings"]["init1SecondDumpHeader"] = second[:3]
        if first[:2] != second[:2] or second[2] - first[2] != 8:
            raise RuntimeError("unexpected genuine EM22 paired-dump displacement")
        comparator = tailor("cmpdum.p", "22", "")
        if emit("cmpdum22", comparator, sizes22, args.frontend / "cpem-em44", False):
            run("link genuine EM22 comparator", ack + ["-.p", "-o", out / "cmpdum22", adapt("cmpdum22"), adapter])
            result = run("execute genuine EM22 comparator", [args.runner, out / "cmpdum22",
                out / "init1.dump", out / "init1-second.dump", out / "init1.image"], required=False, timeout=5)
            report["findings"]["comparator22Exit"] = result.returncode
            if result.returncode == 0:
                raw = (out / "init1.image").read_bytes()
                words = struct.unpack("<" + "h" * (len(raw) // 2), raw)
                rebuilt = [[], []]
                for value, mask in zip(words[2::2], words[3::2]):
                    if mask not in (0, 8):
                        raise RuntimeError("unexpected EM22 relocation mask")
                    for i, dump in enumerate((first, second)):
                        word = (value + (dump[2] if mask else 0)) & 65535
                        rebuilt[i].append(word - 65536 if word >= 32768 else word)
                good = words[:2] == first[:2] and tuple(rebuilt[0]) == first[3:] and tuple(rebuilt[1]) == second[3:]
                report["findings"]["pairedImage22Reconstructed"] = good
                pointer_count = sum(mask == 8 for mask in words[3::2])
                report["findings"]["pairedImage22Pointers"] = pointer_count
                if not good or not pointer_count:
                    raise RuntimeError("paired image does not reconstruct both real dumps")
                first_pointer = next(i for i, mask in enumerate(words[3::2]) if mask == 8)
                for change, label in ((1, "wrong pointer offset"), (-first[2], "omitted relocation")):
                    changed = rebuilt[0].copy()
                    changed[first_pointer] = (changed[first_pointer] + change + 32768) % 65536 - 32768
                    if tuple(changed) == first[3:]:
                        raise RuntimeError("independent reconstruction missed " + label)
                report["findings"]["relocationNegativeControls"] = 2
    except Exception as error:
        report["stoppedAt"] = str(error)
    finally:
        for path in sorted(out.iterdir()):
            if path.is_file() and path.name != "qualification.json":
                report["artifacts"][path.name] = {"bytes": path.stat().st_size, "sha256": sha(path)}
        (out / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("findings", "stoppedAt") if key in report}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
