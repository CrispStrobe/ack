#!/usr/bin/env python3
"""Check C, Pascal, and BASIC frontend regressions on an IEEE Linux target."""

import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]


def run(command, **kwargs):
    print("+ " + shlex.join(map(str, command)), flush=True)
    return subprocess.run(list(map(str, command)), text=True, capture_output=True,
                          timeout=60, **kwargs)


def require_success(result):
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack", type=Path, required=True)
    parser.add_argument("--platform", choices=("linux386", "linux68k"), required=True)
    parser.add_argument("--runner", required=True, help="e.g. qemu-i386 or qemu-m68k")
    args = parser.parse_args()
    ack = args.ack.resolve()
    runner_cmd = shlex.split(args.runner)
    if runner_cmd and Path(runner_cmd[0]).exists():
        runner_cmd[0] = str(Path(runner_cmd[0]).resolve())
    env = dict(os.environ, ACKDIR=str(ack.parent.parent))
    compiler = [ack, "-m" + args.platform]
    count = 0
    with tempfile.TemporaryDirectory(prefix="ack-frontend-") as tmp:
        tmp = Path(tmp)
        cases = [
            (ROOT / "tests/frontend/runtime.c", ["-ansi"], "ACK frontend regressions ok"),
            (ROOT / "lang/basic/test/test36.bas", [], "ACK integer FOR ok"),
            (ROOT / "lang/basic/test/test37.bas", [], "ACK floating FOR ok"),
            (ROOT / "lang/basic/test/test38.bas", [], "ACK BASIC FN ok"),
            (ROOT / "lang/basic/test/test39.bas", [], "ACK BASIC bss/defint/inkey ok"),
            (ROOT / "lang/basic/test/test40.bas", [], "ACK BASIC large DATA ok"),
            (ROOT / "lang/basic/test/test41.bas", [], "ACK BASIC goto/gosub/clear ok"),
            (ROOT / "lang/basic/test/test42.bas", [], "ACK BASIC gwbasic compat ok"),
            (ROOT / "lang/basic/test/test43.bas", [], "ACK BASIC wave2b ok"),
            (ROOT / "tests/frontend/sets.p", [], "ACK Pascal sets ok"),
            (ROOT / "tests/frontend/iso7185.p", [], "ACK Pascal ISO 7185 ok"),
            (ROOT / "tests/pascal-extensions/turbo_string_char.p", [], "ACK Turbo string char ok"),
            (ROOT / "tests/pascal-extensions/turbo_ext2.p", [], "ACK Turbo ext2 ok"),
        ]
        for flags in ([], ["-O6"]):
            for source, language, expected in cases:
                binary = tmp / (source.stem + ("-O6" if flags else "-O0"))
                # ACK retains a normal object before linking; keep it with
                # this test's executable, not in the source checkout.
                require_success(run(compiler + language + flags + ["-o", binary, source], env=env, cwd=tmp))
                result = run(runner_cmd + [binary], env=env, stdin=subprocess.DEVNULL, cwd=tmp)
                require_success(result)
                if result.stdout.strip() != expected:
                    raise RuntimeError("unexpected output: " + repr(result.stdout) + result.stderr)
                count += 1

        # Verify INKEY$ reads a single character from stdin and creator.bas links.
        inkey_src = tmp / "inkey-read.bas"
        inkey_src.write_text('10 K$ = INKEY$\n20 IF K$ <> "Q" THEN STOP\n30 PRINT K$\n40 END\n')
        inkey_bin = tmp / "inkey-read"
        require_success(run(compiler + ["-o", inkey_bin, inkey_src], env=env, cwd=tmp))
        result = run(shlex.split(args.runner) + [inkey_bin], env=env, input="Q")
        require_success(result)
        if result.stdout.strip() != "Q":
            raise RuntimeError("unexpected inkey output: " + repr(result.stdout) + result.stderr)
        count += 1
        require_success(run(compiler + ["-o", tmp / "creator", ROOT / "lang/basic/test/creator.bas"], env=env, cwd=tmp))
        count += 1

        # A BASIC source file whose final line lacks a trailing newline must
        # compile and run cleanly instead of reporting "source line too long".
        noeol_src = tmp / "no-trailing-newline.bas"
        noeol_src.write_bytes(b'10 PRINT "ACK BASIC no-eof-nl ok"\n20 END')
        noeol_bin = tmp / "no-trailing-newline"
        require_success(run(compiler + ["-o", noeol_bin, noeol_src], env=env, cwd=tmp))
        result = run(shlex.split(args.runner) + [noeol_bin], env=env, stdin=subprocess.DEVNULL)
        require_success(result)
        if result.stdout.strip() != "ACK BASIC no-eof-nl ok":
            raise RuntimeError("unexpected no-eof-nl output: " + repr(result.stdout) + result.stderr)
        count += 1

        # Large BASIC DATA tables must stay within pdpv7/cg's string buffer limit,
        # and Pascal CASE statements without an else branch (csa/csb zero targets)
        # plus deep operand stacks (t2.p) must compile cleanly through linuxmips/mcg.
        require_success(run([ack, "-mpdpv7", "-c", "-o", tmp / "test40-pdpv7.o",
                             ROOT / "lang/basic/test/test40.bas"], env=env, cwd=tmp))
        count += 1
        mips_case = tmp / "mips-case.p"
        mips_case.write_text(
            "program p(output); var x: integer; begin x := 5; "
            "case x of 1: writeln(1); 5: writeln(5); 10: writeln(10) end; "
            "case x of 1: writeln(1); 5: writeln(5); 1000: writeln(1000) end end.\n"
        )
        require_success(run([ack, "-mlinuxmips", "-c", "-o", tmp / "mips-case.o", mips_case],
                            env=env, cwd=tmp))
        count += 1
        require_success(run([ack, "-mlinuxmips", "-c", "-o", tmp / "t2-mips.o",
                             ROOT / "lang/pc/test/t2.p"], env=env, cwd=tmp))
        count += 1
        require_success(run([ack, "-mlinuxmips", "-c", "-o", tmp / "t5-mips.o",
                             ROOT / "lang/pc/test/t5.p"], env=env, cwd=tmp))
        count += 1

        # Embedded/ARM backend regression checks: Thumb mcg 8-byte .L pairs
        # (callc.p procedural params), 6502 cg cms > 4 (t1.p sets), and ARM ncg
        # large non-immediate loi plus static-link conformant array lar/sar.
        descr_dir = ack.parent.parent / "share/ack/descr"
        if (descr_dir / "rp2040").exists():
            require_success(run([ack, "-mrp2040", "-c", "-o", tmp / "callc-rp2040.o",
                                 ROOT / "lang/pc/test/callc.p"], env=env, cwd=tmp))
            count += 1
        if (descr_dir / "eater65c02").exists():
            require_success(run([ack, "-meater65c02", "-c", "-o", tmp / "t1-6502.o",
                                 ROOT / "lang/pc/test/t1.p"], env=env, cwd=tmp))
            count += 1
        if (descr_dir / "linuxarm").exists():
            arm_arr = tmp / "arm-arr.p"
            arm_arr.write_text(
                "program p(output);\n"
                "type big = array[1..300] of integer;\n"
                "var b: big; s: array[1..4] of char;\n"
                "procedure takebig(x: big); begin writeln(x[1]) end;\n"
                "procedure outer(var a: array[l..u: integer] of char);\n"
                "  procedure inner; begin a[l] := a[u] end;\n"
                "begin inner end;\n"
                "begin b[1] := 42; takebig(b); s[1] := 'a'; s[4] := 'z'; outer(s) end.\n"
            )
            require_success(run([ack, "-mlinuxarm", "-c", "-o", tmp / "arm-arr.o", arm_arr],
                                env=env, cwd=tmp))
            count += 1

        # Long tokens still go through their ordinary syntax checks.
        malformed_numbers = (
            ("1." + "0" * 700 + "e+", "malformed floating constant"),
            ("0" * 700 + "8", "malformed octal integer constant"),
        )
        for literal, diagnostic in malformed_numbers:
            source = tmp / "long-malformed-number.c"
            source.write_text("double value = " + literal + ";\n")
            result = run(compiler + ["-ansi", "-c", "-o",
                                     tmp / "long-malformed-number.o", source], env=env, cwd=tmp)
            if result.returncode == 0 or diagnostic not in result.stderr:
                raise RuntimeError("missing numeric syntax diagnostic: " + result.stdout + result.stderr)
            count += 1

        # Special values are now legal floating static initializers, covered
        # by runtime.c above. They have no valid integral conversion; reject
        # those casts instead of folding an error return to an apparent zero.
        for expression in ("(int)NAN", "(unsigned int)INFINITY",
                           "(long long)-INFINITY", "(unsigned long long)(0.0 / 0.0)"):
            source = tmp / "static-special.c"
            source.write_text("#include <math.h>\nlong long value = " + expression + ";\n")
            result = run(compiler + ["-ansi", "-c", "-o", tmp / "static-special.o", source], env=env, cwd=tmp)
            if result.returncode == 0 or "cannot convert IEEE special value to integer" not in result.stderr:
                raise RuntimeError("missing special-to-integer diagnostic: " + result.stdout + result.stderr)
            count += 1

        # These are frontend format controls, not execution claims for a
        # legacy machine. Stop at EM so a backend cannot mask a missed check.
        for expression, format_option in (("NAN", "-Vm56"), ("INFINITY", "-Vm56"),
                                           ("(long double)NAN", "-Vx16.4")):
            source = tmp / "unsupported-special.c"
            source.write_text("#include <math.h>\nlong double value = " + expression + ";\n")
            result = run(compiler + ["-ansi", format_option, "-c.k", "-o",
                                     tmp / "unsupported-special.k", source], env=env, cwd=tmp)
            if result.returncode == 0 or "IEEE special value is not supported" not in result.stderr:
                raise RuntimeError("missing unsupported-format diagnostic: "
                                   + result.stdout + result.stderr)
            count += 1

        # Invalid Pascal set element types must be diagnosed without crashing
        # em_pc, including an error-typed expression and either range endpoint.
        bad_sets = [
            ("real-first", "[0.0, 10.0]", "illegal base type of set"),
            ("real-single", "[0.0]", "illegal base type of set"),
            ("real-range", "[0.0..10.0]", "illegal base type of set"),
            ("real-later", "['a', 0.0]", "set element has incompatible type"),
            ("real-upper", "['a'..10.0]", "set element has incompatible type"),
            ("string-first", "['ab']", "illegal base type of set"),
            ("nil-first", "[nil]", "illegal base type of set"),
            ("unknown-first", "[missing]", "not declared"),
        ]
        for name, expression, diagnostic in bad_sets:
            bad_set = tmp / ("bad-set-" + name + ".p")
            bad_set.write_text("program p(output); var s: set of char; begin s := "
                               + expression + " end.\n")
            result = run(compiler + ["-c", "-o", tmp / (name + ".o"), bad_set], env=env, cwd=tmp)
            crashed = (result.returncode < 0 or "died with signal" in result.stderr
                       or "segmentation fault" in result.stderr.lower())
            if result.returncode == 0 or crashed or diagnostic not in result.stderr:
                raise RuntimeError("unexpected " + name + " result: "
                                   + result.stdout + result.stderr)
            count += 1

        # Other malformed Pascal constructs that previously dereferenced NULL
        # or union-aliased pointers during error recovery in em_pc.
        bad_pascal = [
            ("redeclared-label",
             "program p(output); label 1, 1; begin 1: writeln end.\n",
             "label 1 redeclared"),
            ("proc-in-binop",
             "program p(output); var x: integer; procedure q; begin end; begin x := 3 * q end.\n",
             "function call expected"),
            ("proc-in-unop",
             "program p(output); var x: integer; procedure q; begin end; begin x := -q end.\n",
             "function call expected"),
            ("const-for-var",
             "program p(output); const c = 1; var n: integer; begin for c := 1 to 10 do n := c end.\n",
             "can't access a value"),
            ("packed-vs-unpacked-set",
             "program p(output); var a: set of boolean; b: packed set of boolean; "
             "begin a := [true]; b := [true]; if a >= b then writeln end.\n",
             "incompatible types"),
            ("const-var-param",
             "program p(output); const c = 1; procedure q(var x: integer); begin x := 2 end; "
             "begin q(c) end.\n",
             "can't access a value"),
            ("new-nil",
             "program p(output); begin new(nil) end.\n",
             "variable-access expected"),
            ("non-ascii-char",
             "\ufeffprogram p(output); begin end.\n",
             "garbage char"),
            ("heading-param-clash",
             "program p(output); type a = char; b = boolean; "
             "procedure x(c: a; a: b); begin end; begin end.\n",
             "already used in this block"),
            ("forw-type-redecl",
             "program p(output); type q = ^integer; procedure integer; begin end; begin end.\n",
             "already used in this block"),
            ("conf-congruence",
             "program p(output); type t1 = 1..5; t2 = 1..5; "
             "function f(var a: array[l..u: t2] of char): integer; begin f := 0 end; "
             "procedure q(function g(var a: array[l..u: t1] of char): integer); begin end; "
             "begin q(f) end.\n",
             "type incompatibility"),
            ("conf-to-value-conf",
             "program p(output); var x: array[boolean] of char; "
             "procedure q(b: array[l..u: boolean] of char); begin end; "
             "procedure r(var a: array[l..u: boolean] of char); begin q(a) end; "
             "begin r(x) end.\n",
             "type incompatibility"),
            ("non-string-cap",
             "program p(output); var x: foo[10]; begin end.\n",
             '"foo": not a string type'),
            ("bad-string-cap",
             "program p(output); var s: string[foo]; begin end.\n",
             "string length must be an integer constant"),
            ("bad-const-expr",
             "program p(output); var v: integer; procedure f; const c = v; begin writeln(c) end; begin v := 1; f end.\n",
             "constant expected"),
        ]
        for name, program, diagnostic in bad_pascal:
            bad_src = tmp / ("bad-pc-" + name + ".p")
            bad_src.write_text(program)
            result = run(compiler + ["-c", "-o", tmp / ("bad-pc-" + name + ".o"), bad_src], env=env, cwd=tmp)
            crashed = (result.returncode < 0 or "died with signal" in result.stderr
                       or "segmentation fault" in result.stderr.lower())
            if result.returncode == 0 or crashed or diagnostic not in result.stderr:
                raise RuntimeError("unexpected " + name + " result: "
                                   + result.stdout + result.stderr)
            count += 1

        # Wide integer variant tag: rejected cleanly without OOM in strict ISO (-Rpc-s),
        # accepted via sparse selector table in default Turbo/FPC mode.
        wvt_src = tmp / "bad-pc-wide-variant-tag.p"
        wvt_src.write_text(
            "program p(output); type r = record case i: integer of 1: (a: integer) end; "
            "var x: ^r; begin new(x, 1) end.\n"
        )
        wvt_strict = run(compiler + ["-Rpc-s", "-c", "-o", tmp / "bad-pc-wvt-s.o", wvt_src], env=env, cwd=tmp)
        if wvt_strict.returncode == 0 or "range of variant tag too wide" not in wvt_strict.stderr:
            raise RuntimeError("unexpected wide-variant-tag strict result: " + wvt_strict.stderr)
        wvt_default = run(compiler + ["-c", "-o", tmp / "bad-pc-wvt.o", wvt_src], env=env, cwd=tmp)
        if wvt_default.returncode != 0:
            raise RuntimeError("unexpected wide-variant-tag default result: " + wvt_default.stderr)
        count += 1

        # Malformed BASIC constructs that previously crashed em_bem/em_opt or
        # hung in basic.lex during error recovery.
        nested_fors = "".join(
            f"{10 * (i + 1)} FOR I{i} = 1 TO 2\n" for i in range(22)
        ) + "300 END\n"
        bad_basic = [
            ("undeclared-fn",
             "10 PRINT FNA(1)\n20 END\n",
             "Function not declared"),
            ("call-inserted-id",
             "10 CALL 1002\n20 END\n",
             "IDENTIFIER inserted"),
            ("for-depth-overflow",
             nested_fors,
             "too many for statements"),
            ("for-without-next",
             "10 FOR I = 1 TO 5\n20 PRINT I\n30 END\n",
             "FOR without NEXT"),
            ("while-without-wend",
             "10 WHILE 1\n20 PRINT 1\n30 END\n",
             "WHILE without WEND"),
            ("underscore-comment",
             "REM https://example.com/Leap_year\n10 END\n",
             "deleted"),
        ]
        for name, program, diagnostic in bad_basic:
            bad_src = tmp / ("bad-bas-" + name + ".bas")
            bad_src.write_text(program)
            result = run(compiler + ["-c", "-o", tmp / ("bad-bas-" + name + ".o"), bad_src], env=env, cwd=tmp)
            crashed = (result.returncode < 0 or "died with signal" in result.stderr
                       or "segmentation fault" in result.stderr.lower()
                       or "local label" in result.stderr)
            if result.returncode == 0 or crashed or diagnostic not in result.stderr:
                raise RuntimeError("unexpected " + name + " result: "
                                   + result.stdout + result.stderr)
            count += 1

    print(str(count) + " C/Pascal/BASIC frontend checks passed on " + args.platform)


if __name__ == "__main__":
    main()
