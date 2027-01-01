#!/usr/bin/env python3
"""Regression tests for util/ack driver and mktables hardening.

Covers mapflag multi-'*' expansion, RTS variable overwrite ownership,
missing LNAME diagnostics, bare '-' argument parsing, trailing backslash
argument flushing, unclosed expressions, descriptor validation, debug
verbosity formatting, redirection error cleanup, and mktables bounds.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile


def check_san(text: str) -> None:
    for marker in (
        "AddressSanitizer",
        "UndefinedBehaviorSanitizer",
        "runtime error:",
    ):
        if marker in text:
            raise AssertionError(f"sanitizer diagnostic ({marker}):\n{text}")


def run_cmd(
    cmd: list[str],
    env: dict[str, str] | None = None,
    cwd: str | None = None,
    timeout: float = 5.0,
) -> tuple[int, str, str]:
    e = os.environ.copy()
    if env:
        e.update(env)
    e.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        env=e,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    check_san(out)
    check_san(err)
    return proc.returncode, out, err


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack", required=True, help="path to ack driver binary")
    parser.add_argument("--mktables", help="optional path to mktables binary")
    ns = parser.parse_args()
    ack = os.path.abspath(ns.ack)
    mktables = os.path.abspath(ns.mktables) if ns.mktables else None

    cases = 0

    with tempfile.TemporaryDirectory(prefix="ack-driver-") as tmp:
        fe = os.path.join(tmp, "fe")
        mach = os.path.join(tmp, "mach")
        src = os.path.join(tmp, "sample.x")
        out_log = os.path.join(tmp, "args.log")
        helper = os.path.join(tmp, "dump_args.sh")
        with open(src, "w", encoding="utf-8") as f:
            f.write("hello\n")
        with open(helper, "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\nprintf "%s\\n" "$@" > "$ACK_ARG_LOG"\n')
        os.chmod(helper, 0o755)

        def run_ack(
            fe_txt: str,
            mach_txt: str,
            args: list[str],
            extra_env: dict[str, str] | None = None,
        ) -> tuple[int, str, str, list[str]]:
            with open(fe, "w", encoding="utf-8") as f:
                f.write(fe_txt)
            with open(mach, "w", encoding="utf-8") as f:
                f.write(mach_txt)
            if os.path.exists(out_log):
                os.unlink(out_log)
            e = {"ACKFE": fe, "ACK_ARG_LOG": out_log}
            if extra_env:
                e.update(extra_env)
            rc, out, err = run_cmd([ack, f"-m{mach}", *args], env=e, cwd=tmp)
            logged: list[str] = []
            if os.path.exists(out_log):
                with open(out_log, "r", encoding="utf-8") as f:
                    logged = f.read().splitlines()
            return rc, out, err, logged

        # 1. Multiple '*' substitutions in a single mapflag assignment
        rc, out, err, logged = run_ack(
            (
                "callname ack\n"
                "name p\n"
                "from .x\n"
                "to .y\n"
                f"program {helper}\n"
                "mapflag -Z* FOO=*-*\n"
                "args {FOO} < >\n"
                "end\n"
            ),
            "",
            ["-Zabc", "-c.y", src],
        )
        assert rc == 0, f"double_star failed: rc={rc} out={out} err={err}"
        assert logged and logged[0] == "abc-abc", f"unexpected args: {logged}"
        cases += 1

        # 2. Multiple '*' with [letters]+ capture
        rc, out, err, logged = run_ack(
            (
                "callname ack\n"
                "name p\n"
                "from .x\n"
                "to .y\n"
                f"program {helper}\n"
                "mapflag -W[ab]+ FOO=*+*\n"
                "args {FOO} < >\n"
                "end\n"
            ),
            "",
            ["-Waba", "-c.y", src],
        )
        assert rc == 0 and logged and logged[0] == "aba+aba", f"letters+ failed: {rc} {logged}"
        cases += 1

        # 3. Linker mapflag overwriting RTS (previously freed static ".")
        rc, out, err, logged = run_ack(
            "callname ack\n",
            (
                "name ld\n"
                "linker\n"
                "from .o\n"
                "to .out\n"
                "outfile a.out\n"
                f"program {helper}\n"
                "mapflag -Q RTS=custom_rts\n"
                "args {RTS} < >\n"
                "end\n"
            ),
            ["-Q", "-lfoo"],
        )
        assert rc == 0, f"rts_overwrite failed: rc={rc} out={out} err={err}"
        assert logged and logged[0] == "custom_rts", f"unexpected RTS: {logged}"
        cases += 1

        # 4. Linker mapflag matching library without setting LNAME
        rc, out, err, _ = run_ack(
            "callname ack\n",
            (
                "name ld\n"
                "linker\n"
                "from .o\n"
                "to .out\n"
                "outfile a.out\n"
                f"program {helper}\n"
                "mapflag -l* OTHER=*\n"
                "args < >\n"
                "end\n"
            ),
            ["-lfoo"],
        )
        combined = out + err
        assert rc != 0 and "LNAME" in combined, f"missing_lname: rc={rc} {combined}"
        cases += 1

        # 5. Bare '-' argument (no OOB read on argp[2])
        rc, out, err, _ = run_ack(
            (
                "callname ack\n"
                "name p\n"
                "from .x\n"
                "to .y\n"
                f"program {helper}\n"
                "args < >\n"
                "end\n"
            ),
            "",
            ["-"],
        )
        assert rc == 0, f"bare_dash failed: rc={rc} out={out} err={err}"
        cases += 1

        # 6. Trailing backslash in args line is flushed as final argument
        rc, out, err, logged = run_ack(
            (
                "callname ack\n"
                "name p\n"
                "from .x\n"
                "to .y\n"
                f"program {helper}\n"
                "args < > foo\\\\\n"
                "end\n"
            ),
            "",
            ["-c.y", src],
        )
        assert rc == 0, f"trailing_bslash failed: rc={rc} out={out} err={err}"
        assert len(logged) == 3 and logged[2] == "foo", f"unexpected args: {logged}"
        cases += 1

        # 7. Unclosed conditional expression in args line
        rc, out, err, _ = run_ack(
            (
                "callname ack\n"
                "name p\n"
                "from .x\n"
                "to .y\n"
                f"program {helper}\n"
                "args (.x:.y=bad < >\n"
                "end\n"
            ),
            "",
            ["-c.y", src],
        )
        assert "unclosed expression" in (out + err), f"expected warning: {out + err}"
        cases += 1

        # 8. Missing '=' in var assignment
        rc, out, err, _ = run_ack(
            (
                "callname ack\n"
                "var NOEQUALS\n"
                "name p\n"
                "from .x\n"
                "to .y\n"
                f"program {helper}\n"
                "args < >\n"
                "end\n"
            ),
            "",
            ["-c.y", src],
        )
        assert rc != 0 and "Missing =" in (out + err), f"missing_eq: rc={rc} {out + err}"
        cases += 1

        # 9. Missing cpp phase with prep always
        rc, out, err, _ = run_ack(
            (
                "callname ack\n"
                "name p\n"
                "from .x\n"
                "to .y\n"
                f"program {helper}\n"
                "prep always\n"
                "args < >\n"
                "end\n"
            ),
            "",
            ["-c.y", src],
        )
        assert rc != 0 and "No cpp present" in (out + err), f"missing_cpp: {rc} {out + err}"
        cases += 1

        # 10. Empty required phase fields rejected
        for field_name, block in (
            ("empty_name", "name\nfrom .x\nto .y\nprogram /bin/true\nend\n"),
            ("empty_to", "name p\nfrom .x\nto\nprogram /bin/true\nend\n"),
            ("empty_prog", "name p\nfrom .x\nto .y\nprogram\nend\n"),
        ):
            rc, out, err, _ = run_ack("callname ack\n" + block, "", ["-c.y", src])
            assert rc != 0 and "insufficient specification" in (out + err), (
                f"{field_name}: rc={rc} {out + err}"
            )
            cases += 1

        # 11. Duplicate phase keys warn cleanly without leaking
        rc, out, err, _ = run_ack(
            (
                "callname ack\n"
                "name p\n"
                "from .x\n"
                "from .x\n"
                "to .y\n"
                "to .y\n"
                f"program {helper}\n"
                f"program {helper}\n"
                "args < >\n"
                "args < >\n"
                "end\n"
            ),
            "",
            ["-c.y", src],
        )
        assert rc == 0 and "specified twice" in (out + err), f"dup_keys: rc={rc} {out + err}"
        cases += 1

        # 12. Combiner with only -l inputs under -v4 debug verbosity
        rc, out, err, _ = run_ack(
            "callname ack\n",
            (
                "name ld\n"
                "linker\n"
                "from .o\n"
                "to .out\n"
                "outfile a.out\n"
                f"program {helper}\n"
                "args < >\n"
                "end\n"
            ),
            ["-v4", "-lfoo"],
        )
        assert rc == 0 and "(combined)" in (out + err), f"v4_combiner: rc={rc} {out + err}"
        cases += 1

        # 13. Numeric option overflow checks (-O, -v)
        for bad_opt in ("-O99999999999999999999", "-v99999999999999999999"):
            rc, out, err, _ = run_ack("callname ack\n", "", [bad_opt])
            assert rc != 0 and "out of range" in (out + err), f"{bad_opt}: rc={rc} {out + err}"
            cases += 1

        rc, out, err, _ = run_ack("callname ack\n", "", ["-v2147483647", "-v1"])
        assert rc != 0 and "out of range" in (out + err), f"v_sum_ovf: rc={rc} {out + err}"
        cases += 1

        # 14. Redirection failure on missing stdin file returns cleanly
        missing_src = os.path.join(tmp, "does_not_exist.x")
        rc, out, err, _ = run_ack(
            (
                "callname ack\n"
                "name p\n"
                "from .x\n"
                "to .y\n"
                "stdin\n"
                "stdout\n"
                f"program {helper}\n"
                "end\n"
            ),
            "",
            ["-c.y", missing_src],
        )
        assert rc != 0 and "cannot open" in (out + err), f"stdin_fail: rc={rc} {out + err}"
        cases += 1

        # 15-17. mktables bounds and formatting
        if mktables:
            mk_dir = os.path.join(tmp, "mk")
            os.mkdir(mk_dir)

            # 15. No arguments -> usage error, no NULL deref
            rc, out, err = run_cmd([mktables], cwd=mk_dir)
            assert rc != 0 and "Usage:" in (out + err), f"mk_no_args: rc={rc} {out + err}"
            cases += 1

            # 16. Long directory path (>200 chars) -> no buffer overflow
            long_base = os.path.join(mk_dir, "d" * 120, "e" * 120)
            os.makedirs(os.path.join(long_base, "descr"))
            with open(os.path.join(long_base, "descr", "fe"), "wb") as f:
                f.write(b"callname ack\n")
            rc, out, err = run_cmd([mktables, long_base, "fe"], cwd=mk_dir)
            assert rc == 0, f"mk_long_dir: rc={rc} {out + err}"
            with open(os.path.join(mk_dir, "intable.c"), "r", encoding="utf-8") as f:
                intab_text = f.read()
            assert "/* fe */" in intab_text
            cases += 1

            # 17. Non-ASCII byte in descriptor does not emit double comma ",,"
            with open(os.path.join(long_base, "descr", "bin"), "wb") as f:
                f.write(b"a\xffb\n")
            rc, out, err = run_cmd([mktables, long_base, "bin"], cwd=mk_dir)
            assert rc == 0, f"mk_nonascii: rc={rc} {out + err}"
            with open(os.path.join(mk_dir, "intable.c"), "r", encoding="utf-8") as f:
                intab_text = f.read()
            assert ",," not in intab_text, f"double comma in intable.c:\n{intab_text}"
            cases += 1

    print(f"test-ack-driver: {cases} cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
