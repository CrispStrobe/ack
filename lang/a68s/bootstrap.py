#!/usr/bin/env python3
"""Build the real historical A68 frontend or run its bootstrap controls.

Builds CPEM (a specialized Pascal compiler), executes Pascal controls through
it, and builds/runs the first actual A68 initialization executable. Optional
flags continue through all five initialization passes and the nine-module
Algol 68 frontend. No target Algol runtime is installed or advertised.

Requires a native ACK staging tree and its generated em_data headers. Use
--model 24 --host em24 or --model 44 --host em44 with matching C/Pascal libraries
and the full EM interpreter for a bootstrap with no target CPU emulator. The
Linux i386 route remains available for an independent 4/4 comparison; --emvm
adds a runner-boundary control.
All generated files remain below --workdir. No source or staging files change.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

try:
    import resource
except ImportError:  # Python on Windows has no POSIX resource module.
    resource = None


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from lang.a68s.models import MODELS
BASE = "101 2 103 104 105 111 122 123 24 125 32 133 41 42 150 151 152 153 154 155 161 112 13 119"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()



def validate_image(first_path, second_path, image_path, profile):
    """Reconstruct both real initialization dumps from a model's image."""
    def values(path):
        raw = path.read_bytes()
        if len(raw) % 4:
            raise RuntimeError("partial ADDRINT in " + str(path))
        return struct.unpack("<" + "i" * (len(raw) // 4), raw)
    first, second, image = values(first_path), values(second_path), values(image_path)
    word, displacement = profile["word_bytes"], profile["heap_displacement"]
    if first[:2] != second[:2] or image[:2] != first[:2] or second[2] - first[2] != displacement:
        raise RuntimeError("inconsistent initialization image headers or heap displacement")
    if len(first) != 3 + sum(first[:2]) // word or len(second) != len(first) or len(image[2:]) % 2:
        raise RuntimeError("incomplete initialization image data")
    rebuilt, pointers = [[], []], 0
    for left, right in zip(image[2::2], image[3::2]):
        mask, value = (left, right) if word == 2 else (right, left)
        if mask == 0:
            rebuilt[0].append(value)
            rebuilt[1].append(value)
        elif mask == displacement:
            pointers += 1
            for i, original in enumerate((first, second)):
                pointer = (value + original[2]) & 0xffffffff
                if word == 2:
                    for part in (pointer & 65535, pointer >> 16):
                        rebuilt[i].append(part - 65536 if part >= 32768 else part)
                else:
                    rebuilt[i].append(pointer - 4294967296 if pointer >= 2147483648 else pointer)
        else:
            raise RuntimeError("unexpected relocation mask " + str(mask))
    if not pointers or tuple(rebuilt[0]) != first[3:] or tuple(rebuilt[1]) != second[3:]:
        raise RuntimeError("initialization image does not reconstruct both actual dumps")
    return {"globalBytes": first[0], "heapBytes": first[1], "imageBytes": image_path.stat().st_size,
        "firstHeapAddress": first[2], "secondHeapAddress": second[2], "pointerCount": pointers,
        "reconstructedWordCount": len(rebuilt[0])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ackdir", type=Path, required=True)
    parser.add_argument("--em-headers", type=Path, required=True,
                        help="directory containing generated em_spec.h/em_mnem.h/em_pseu.h")
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--emvm", type=Path, help="optional restricted EM22 runner boundary control")
    parser.add_argument("--model", choices=tuple(MODELS), default="44")
    parser.add_argument("--host", choices=("linux386", "em44", "em24"),
                        help="execute bootstrap tools natively or in the full EM interpreter")
    parser.add_argument("--pascal-compiler", type=Path,
                        help="optional independent em_pc bootstrap compiler")
    parser.add_argument("--backend", type=Path,
                        help="optional independently repaired Linux i386 NCG")
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--full-init", action="store_true",
                        help="continue through the four remaining historical initialization passes")
    parser.add_argument("--full-frontend", action="store_true",
                        help="also build the actual A68 compiler and emit a tiny Algol program")
    parser.add_argument("--build-only", action="store_true",
                        help="build all compiler images without probe-only controls")
    parser.add_argument("--step-timeout", type=int, default=os.getenv("ACK_A68_STEP_TIMEOUT", "30"),
                        help="seconds per bootstrap command (ACK_A68_STEP_TIMEOUT, default 30)")
    args = parser.parse_args()
    if args.step_timeout <= 0:
        parser.error("--step-timeout must be positive")
    args.host = args.host or ("em24" if args.model == "24" else "linux386")
    if args.model == "24" and args.host != "em24":
        parser.error("model24 currently uses its genuine EM24 bootstrap host")
    profile = MODELS[args.model]
    base = BASE.rsplit("112 13 119", 1)[0] + profile["selectors"]
    frontend_name = "a68s" + args.model
    args.full_frontend |= args.build_only
    for name in ("ackdir", "em_headers", "runner", "emvm", "workdir"):
        value = getattr(args, name)
        if value:
            setattr(args, name, value.resolve())
    if args.pascal_compiler:
        args.pascal_compiler = args.pascal_compiler.resolve()
    if args.backend:
        args.backend = args.backend.resolve()
    object_suffix = ".m" if args.host in ("em24", "em44") else ".o"
    out = args.workdir
    out.mkdir(parents=True, exist_ok=True)
    inc = out / "include"
    inc.mkdir(exist_ok=True)
    env = os.environ.copy()
    env["ACKDIR"] = str(args.ackdir)
    if resource:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    ack = args.ackdir / "bin/ack"
    ack_prefix = [ack] + (["-Rpc=" + str(args.pascal_compiler)]
                         if args.pascal_compiler else [])
    if args.backend:
        ack_prefix.append("-Rbe=" + str(args.backend))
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
                                    capture_output=True, timeout=args.step_timeout)
            record.update(returncode=result.returncode,
                          stderr=result.stderr.decode(errors="replace"))
            if stdout_file:
                stdout_file.write_bytes(result.stdout)
                record.update(stdoutFile=stdout_file.name,
                              stdoutSha256=sha(stdout_file), stdoutBytes=len(result.stdout))
            else:
                record["stdout"] = result.stdout.decode(errors="replace")
        except subprocess.TimeoutExpired as error:
            record.update(timeoutSeconds=args.step_timeout,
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
                     (base + " " + flags + " 300\n").encode(),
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
        control = "".join(str(size) + "\n" for size in profile["sizes"]) + name + ".p\n" + options
        error_file.write_text(control)
        result = run("cpem emit " + name, [args.runner, out / ("cpem-" + args.host),
                     out / (name + ".k"), error_file], data,
                     must_succeed=not allow_failure)
        records[-1].update(control=control, diagnostics=error_file.read_text(),
                           sourceBytes=len(data), compactEmBytes=(out / (name + ".k")).stat().st_size)
        if not allow_failure and error_file.read_bytes():
            raise RuntimeError("CPEM diagnostics for " + name)
        return result.returncode == 0 and not error_file.read_bytes()

    def adapt(name, startup=True, heap=False):
        # Resolve static EXC operations before textual decoding. Decoding and
        # re-encoding an unoptimized multi-argument CON changes line counts.
        run("optimize " + name, [args.ackdir / "lib/ack/em_opt", profile["optimizer"],
             out / (name + ".k")], stdout_file=out / (name + ".m"))
        result = run("decode " + name, [args.ackdir / "lib/ack/em_decode",
                     out / (name + ".m")], stdout_file=out / (name + "-opt.e"))
        data = result.stdout.replace(b"$m_a_i_n", b"$_m_a_i_n")
        if startup:
            data = data.replace(b"$_ini", b"$_c68ini")
        if heap:
            data = data.replace(b"$_new", b"$_c68new").replace(b"$_dis", b"$_c68dis")
        path = out / (name + ("-adapted.e" if startup else "-entry-only.e"))
        path.write_bytes(data)
        return path

    def link(label, name, inputs, object_only=False, allow_failure=False):
        command = ack_prefix + ["-m" + args.host, "-O1", "-.p",
                   "-I" + str(ROOT / "lang/pc/include"), "-I" + str(ROOT / "h")]
        if object_only:
            command.append("-c" + object_suffix)
        return run(label, command + ["-o", out / name] + inputs,
                   must_succeed=not allow_failure)

    scope = "specialized Pascal bootstrap and first A68 initialization"
    if args.full_init:
        scope = "Pascal bootstrap and all five A68 initialization passes"
    if args.full_frontend:
        scope = "native A68 frontend source emission; target runtime remains unqualified"
    summary = {"host": args.host, "model": args.model, "cpemSizes": profile["sizes"], "scope": scope,
               "completeAlgol68Route": False}
    try:
        source("lang/a68s/bootstrap.py")
        source("lang/a68s/models.py")
        for header in ("em_mes.h", "em_reg.h"):
            source("h/" + header)
        for header in ("pc.h", "pc_err.h", "pc_file.h", "pc_math.h"):
            source("lang/pc/include/" + header)
        for header in ("em_spec.h", "em_mnem.h", "em_pseu.h"):
            shutil.copyfile(args.em_headers / header, inc / header)
        (inc / "pc_size.h").write_bytes(source("lang/a68s/cpem/pc_size.h"))
        data = source("lang/a68s/cpem/cpem.p")
        before = b"{$s+ : test conformancy to standard}"
        assert data.count(before) == 1
        (out / "cpem-bootstrap.p").write_bytes(data.replace(
            before, b"{$s- : keep existing assertion syntax during bootstrap}"))
        for platform in ((args.host, "em22") if args.emvm else (args.host,)):
            prefix = ack_prefix if platform == "linux386" else [x for x in ack_prefix
                     if not str(x).startswith("-Rbe=")]
            run("build cpem " + platform, prefix + ["-m" + platform, "-O1", "-P",
                 "-DSTANDARD=1", "-DCHL", "-I" + str(inc), "-I" + str(ROOT / "h"),
                 "-o", out / ("cpem-" + platform), out / "cpem-bootstrap.p"])
        source("lang/a68s/util/tailor.p")
        run("build tailor", ack_prefix + ["-m" + args.host, "-O1", "-o", out / "tailor",
             ROOT / "lang/a68s/util/tailor.p"])
        adapter = ROOT / "lang/a68s/liba68s/ini.c"
        heap = ROOT / profile["heap"]
        source("lang/a68s/liba68s/ini.c")
        source(profile["heap"])
        if not args.build_only:
            source(profile["heap_controls"])
            for optimization in (0, 1):
                binary = out / ("heap-controls-O" + str(optimization))
                run("build heap controls O" + str(optimization), ack_prefix + ["-m" + args.host,
                    "-O" + str(optimization), "-DACK_A68_HEAP_SIZE=512",
                    "-I" + str(ROOT / "lang/pc/include"), "-I" + str(ROOT / "h"),
                    "-o", binary, ROOT / profile["heap_controls"], heap, "-lpascal"])
                result = run("execute heap controls O" + str(optimization), [args.runner, binary])
                assert result.stdout == profile["heap_output"] and not result.stderr
                for case in ("double-free", "interior", "outside", "size", "exhaustion"):
                    result = run("heap negative O%d %s" % (optimization, case),
                        [args.runner, binary, case], must_succeed=False)
                    assert result.returncode != 0 and not result.stdout
                    expected = b"heap overflow" if case == "exhaustion" else b"dispose error"
                    assert expected in result.stderr
            hello = source("tests/a68-bootstrap/hello.p")
            emit("tiny", hello)
            unadapted = link("unadapted entry negative control", "tiny-unadapted",
                             [out / "tiny.k"], allow_failure=True)
            if args.host in ("em24", "em44") and unadapted.returncode == 0:
                result = run("unadapted EM startup negative control", [args.runner, out / "tiny-unadapted"],
                             must_succeed=False)
                assert result.returncode != 0
            else:
                assert unadapted.returncode != 0 and b"__m_a_i_n" in unadapted.stderr
            link("entry-only link", "tiny-entry-only", [adapt("tiny", False)])
            entry_only = run("entry-only runtime negative control",
                             [args.runner, out / "tiny-entry-only"], must_succeed=False)
            assert entry_only.returncode != 0
            link("real startup adapter link", "tiny-adapted", [adapt("tiny"), adapter])
            result = run("real startup adapter execution", [args.runner, out / "tiny-adapted"])
            assert result.stdout == b"A68 bootstrap Pascal\n" and result.stderr == b""
            summary["pascalBootstrapExactOutput"] = result.stdout.decode()
            if args.emvm:
                vm = run("current EM runner boundary", [args.emvm, out / "cpem-em22"],
                         hello, must_succeed=False)
                summary["existingEmRunnerExit"] = vm.returncode

            sets = source("tests/a68-bootstrap/sets.p")
            for name, data, expected in (
                ("sets", sets, b"CPEM sets OK\n"),
                ("sets-negative", sets.replace(b"n<>12", b"n<>13"),
                 b"FAIL sparse set\nCPEM sets OK\n"),
            ):
                emit(name, data)
                link("set control link " + name, name, [adapt(name), adapter])
                result = run("set control execute " + name, [args.runner, out / name])
                assert result.stdout == expected and not result.stderr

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
            link("native object " + name, name + object_suffix, [adapt(name, heap=True)], object_only=True)
        for name in ("pcalls.e", "getaddr.e"):
            source("lang/a68s/aem/" + name)
        link("actual A68 init1 link", "a68-init1", [ROOT / "lang/a68s/aem/pcalls.e",
             out / ("a68-init1" + object_suffix), ROOT / "lang/a68s/aem/getaddr.e", out / ("a68-lx1" + object_suffix), adapter, heap])
        run("actual A68 init1 execution", [args.runner, out / "a68-init1", "/dev/null",
             "/dev/null", out / "init1.lst", "/dev/null", out / "init1.dump"])
        summary["init1Listing"] = (out / "init1.lst").read_text()
        summary["init1DumpBytes"] = (out / "init1.dump").stat().st_size
        # The next historical step is deliberately measured, not assumed.
        comparator = tailor("cmpdum.p", "")
        summary["cmpdumCompiled"] = emit("cmpdum", comparator, "e1.\n", True)
        if summary["cmpdumCompiled"]:
            link("actual cmpdum link", "cmpdum", [adapt("cmpdum"), adapter])
            source("lang/a68s/aem/Makefile")
            run("actual A68 init1 second dump", [args.runner, out / "a68-init1", "/dev/null",
                 ROOT / "lang/a68s/aem/Makefile", out / "init1-second.lst", "/dev/null",
                 out / "init1-second.dump"])
            run("actual cmpdum execution", [args.runner, out / "cmpdum", out / "init1.dump",
                 out / "init1-second.dump", out / "init1.image"])
            summary["comparedInit1ImageBytes"] = (out / "init1.image").stat().st_size
            summary["init1Relocation"] = validate_image(out / "init1.dump",
                out / "init1-second.dump", out / "init1.image", profile)

        if args.full_init or args.full_frontend:
            if not summary["cmpdumCompiled"]:
                raise RuntimeError("initialization needs a working cmpdum")
            decl2 = tailor("a68sdec.p", "70 171 72 73 174 175 176 177 178")
            decl4 = tailor("a68sdec.p", "70 171 172 73 74 75 176 177 178")
            decl5 = tailor("a68sdec.p", "70 171 172 173 174 75 76 177 78")
            for name, decl, flags in (("a68-lx2", decl2, "281 82 284 285 286"),
                                      ("a68-lx4", decl4, "281 282 84 285 286")):
                emit(name, decl + tailor("a68sint.p", "") + tailor("a68s1lx.p", flags), "e1.\n")
                link("native object " + name, name + object_suffix, [adapt(name, heap=True)], object_only=True)
            passes = (
                (2, decl4, "84", "83", "a68sin.p", "181 83 84", "a68-lx4" + object_suffix),
                (3, decl2, "82", "82", "a68spar.p", "82", "a68-lx2" + object_suffix),
                (4, decl4, "84", "85", "a68ssp.p", "85", "a68-lx4" + object_suffix),
                (5, decl5, "", "86", "a68scod.p", "86", None),
            )
            for number, decl, interface, dump, implementation, flags, extra in passes:
                name = "a68-init" + str(number)
                data = decl + tailor("a68sint.p", interface) + tailor("a68sdum.p", dump)
                data += tailor(implementation, flags)
                emit(name, data, "e1.\n")
                inputs = [ROOT / "lang/a68s/aem/pcalls.e", adapt(name, heap=True),
                          ROOT / "lang/a68s/aem/getaddr.e", out / ("a68-lx1" + object_suffix), adapter, heap]
                if extra:
                    inputs.append(out / extra)
                link("actual A68 init link " + str(number), name, inputs)
                syntax = ROOT / "lang/a68s/aem/syntax" if number == 3 else "/dev/null"
                if number == 3:
                    source("lang/a68s/aem/syntax")
                for variant, second_input in (("first", "/dev/null"),
                        ("second", ROOT / "lang/a68s/aem/Makefile")):
                    run("actual A68 init execute %s %s" % (number, variant),
                        [args.runner, out / name, syntax, second_input,
                         out / (name + "-" + variant + ".lst"),
                         out / ("init%d.image" % (number - 1)),
                         out / (name + "-" + variant + ".dump")])
                run("compare A68 init " + str(number), [args.runner, out / "cmpdum",
                    out / (name + "-first.dump"), out / (name + "-second.dump"),
                    out / ("init%d.image" % number)])
                relocation = validate_image(out / (name + "-first.dump"),
                    out / (name + "-second.dump"), out / ("init%d.image" % number), profile)
                summary.setdefault("laterInitRelocations", []).append({"pass": number} | relocation)
                summary["lastComparedInitPass"] = number
        if args.full_frontend:
            decl6 = tailor("a68sdec.p", "70 171 172 73 174 175 76 77 78")
            front = {"a68-lx1s1": tailor("a68sdec.p", "70 71 172 73 174 175 176 177 178")
                     + tailor("a68s1lx.p", "81 282 284 285 286")
                     + source("lang/a68s/aem/dec_main_s1.p")}
            modules = (
                ("a68s1ce", decl6, "182 183 184 185 186 87", "87"),
                ("a68s1cg", decl6, "182 183 184 185 86 187", "86"),
                ("a68s1md", decl6, "182 183 84 185 186 187", "84"),
                ("a68s1s1", decl4, "182 183 184 85 186 187", "85"),
                ("a68s1s2", decl4, "182 83 184 185 186 187", "83"),
                ("a68s1pa", decl2, "82 183 184 185 186 187", "82"),
            )
            for name, decl, interface, implementation in modules:
                front[name] = decl + tailor("a68s1int.p", interface)
                front[name] += tailor(name + ".p", implementation)
            objects = [out / ("a68-lx2" + object_suffix), out / ("a68-lx4" + object_suffix)]
            for name, data in front.items():
                emit(name, data, "e1.\n")
                link("frontend native object " + name, name + object_suffix,
                     [adapt(name, heap=True)], object_only=True)
                objects.append(out / (name + object_suffix))
            link("actual A68 frontend link", frontend_name, [ROOT / "lang/a68s/aem/pcalls.e",
                 ROOT / "lang/a68s/aem/getaddr.e"] + objects + [adapter, heap])
            summary["algolFrontendBuilt"] = True
            if not args.build_only:
                data = b'.PR POINT .PR\n.BEGIN PRINT(("ACK Algol 68", NEWLINE)) .END\n'
                (out / "hello.8").write_bytes(data)
                result = run("actual Algol source emission", [args.runner, out / frontend_name,
                     out / "hello.8", out / "hello.k", out / "hello.lst",
                     out / "init5.image", "/dev/null"], must_succeed=False)
                summary["algolEmissionExit"] = result.returncode
                summary["algolListing"] = (out / "hello.lst").read_text()
                summary["algolCompactEmBytes"] = (out / "hello.k").stat().st_size
        summary["status"] = "bounded probe complete"
    except Exception as error:
        summary.update(status="probe failed", error=str(error))
        raise
    finally:
        tools = [ack, args.runner] + ([args.emvm] if args.emvm else []) + [args.ackdir / "lib/ack" / name
                for name in ("em_pc", "em_opt", "em_decode", "em_encode")]
        tools += [args.ackdir / "share/ack" / platform / name
                  for platform in ((args.host, "em22") if args.emvm else (args.host,))
                  for name in ("libpascal.a", "libc.a", "libsys.a", "libend.a")]
        if args.pascal_compiler:
            tools.append(args.pascal_compiler)
        if args.backend:
            tools.append(args.backend)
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
