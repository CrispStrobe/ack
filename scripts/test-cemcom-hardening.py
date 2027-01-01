#!/usr/bin/env python3
"""Regression tests for lang/cem/cemcom.ansi and modules/src/input hardening.

Covers EOF/CR input handling, non-ASCII table bounds, CLI option validation,
literal/constant folding bounds, prototype parameter stack bounds, switch
range iteration at INT64_MAX, type/struct size overflow, and -g stabs output.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile


def run_cem(
    cemcom: str,
    src: bytes,
    args: list[str] | None = None,
    timeout: float = 5.0,
) -> tuple[int, str]:
    with tempfile.TemporaryDirectory(prefix="ack-cemcom-") as tmp:
        inp = os.path.join(tmp, "t.c")
        out = os.path.join(tmp, "t.k")
        with open(inp, "wb") as f:
            f.write(src)
        cmd = [cemcom, *(args or []), inp, out]
        env = os.environ.copy()
        env.setdefault("ASAN_OPTIONS", "detect_leaks=0")
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            timeout=timeout,
        )
        stderr = proc.stderr.decode("utf-8", "replace")
        for marker in (
            "AddressSanitizer",
            "UndefinedBehaviorSanitizer",
            "runtime error:",
        ):
            if marker in stderr:
                raise AssertionError(f"sanitizer diagnostic ({marker}):\n{stderr}")
        return proc.returncode, stderr


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cemcom", required=True, help="path to em_cemcom.ansi")
    ns = parser.parse_args()
    cemcom = ns.cemcom

    cases = 0

    def expect_ok(name: str, src: bytes, args: list[str] | None = None) -> None:
        nonlocal cases
        rc, err = run_cem(cemcom, src, args)
        if rc != 0:
            raise AssertionError(f"[{name}] expected rc=0, got {rc}:\n{err}")
        cases += 1

    def expect_err(
        name: str, src: bytes, needle: str, args: list[str] | None = None
    ) -> None:
        nonlocal cases
        rc, err = run_cem(cemcom, src, args)
        if rc == 0 or needle not in err:
            raise AssertionError(
                f"[{name}] expected rc!=0 and {needle!r} in stderr, got rc={rc}:\n{err}"
            )
        cases += 1

    # 1. EOF and trailing CR handling in inp_pkg.body, skip.c, domacro.c, LLlex.c
    expect_ok("eof_pragma", b"#pragma foo")
    expect_ok("eof_line_directive", b'# 1 "foo.c"')
    expect_ok("trailing_cr_at_eof", b"int x;\r")
    expect_ok("trailing_crlf", b"int x;\r\n")
    expect_err("eof_bare_hash", b"#", "illegal # line")
    expect_err("bare_hash_keeps_next_line", b"#\nint x = ;\n", "illegal # line")
    expect_err("eof_char_const", b"int x = 'a", "end-of-file inside character constant")
    expect_err(
        "eof_char_backslash", b"int x = '\\", "end-of-file inside character constant"
    )
    expect_err("eof_string_const", b'char *s = "abc', "end-of-file inside string")
    expect_err("eof_string_backslash", b'char *s = "\\', "end-of-file inside string")

    # 2. Non-ASCII character table bounds in class.h / LLlex.c / skip.c
    expect_ok("non_ascii_in_pragma", b"#pragma caf\xc3\xa9\n")
    expect_ok("non_ascii_in_string", b'char *s = "caf\xc3\xa9";\n')
    expect_ok("non_ascii_escape_in_string", b'char *s = "\\\xc3";\n')
    expect_err("non_ascii_after_ident", b"int x\xc3\xa9;\n", "non-ascii")
    expect_err("non_ascii_after_num", b"int x = 1\xc3\xa9;\n", "non-ascii")

    # 3. CLI option parsing bounds in options.c & init_cst()
    expect_err("dash_dash_empty", b"int x;\n", "malformed -- option", ["--"])
    expect_err("dash_dash_highbit", b"int x;\n", "illegal option", ["--\xff"])
    expect_err("txt2int_overflow_M", b"int x;\n", "numeric option overflow", ["-M9999999999"])
    expect_err("txt2int_overflow_S", b"int x;\n", "numeric option overflow", ["-S9999999999"])
    expect_err("switch_density_zero", b"int x;\n", "malformed -S option", ["-S0"])
    expect_err("bad_V_int_size", b"int x;\n", "invalid int size", ["-Vi100"])
    expect_err("bad_V_word_overflow", b"int x;\n", "word size", ["-Vw2000000000"])

    # 4. Lexer / constant folding bounds in LLlex.c & cstoper.c
    expect_ok("long_hex_escape", b'char *s = "\\x123456789abcdef";\n')
    expect_err("zero_LL_without_long_long", b"int x = 0LL;\n", "no long long")
    expect_err(
        "overflow_LL_without_long_long",
        b"int x = 999999999999999999999999LL;\n",
        "no long long",
    )
    expect_ok("valid_LL_with_Vq8", b"long long x = 0LL + 9223372036854775807LL;\n", ["-Vq8"])

    # 5. Prototype parameter stack overflow in proto.c
    params = ", ".join(f"int a{i}" for i in range(40))
    expect_err(
        "proto_pstack_overflow",
        f"void f({params}); void g(void) {{ f(1); }}\n".encode(),
        "too many parameters",
    )

    # 6. Switch table at INT64_MAX & duplicate case formatting in switch.c
    expect_ok(
        "switch_int64_max_csa",
        (
            b"void f(long long x) {\n"
            b"  switch (x) {\n"
            b"    case 9223372036854775806LL: break;\n"
            b"    case 9223372036854775807LL: break;\n"
            b"  }\n"
            b"}\n"
        ),
        ["-Vq8"],
    )
    expect_err(
        "switch_duplicate_case_64",
        (
            b"void f(long long x) {\n"
            b"  switch (x) {\n"
            b"    case 9223372036854775807LL: break;\n"
            b"    case 9223372036854775807LL: break;\n"
            b"  }\n"
            b"}\n"
        ),
        "multiple case entry for value 9223372036854775807",
        ["-Vq8"],
    )

    # 7. Type and struct size overflow in type.c, declarator.c, struct.c
    expect_err("array_mul_overflow", b"int a[0x7fffffff][0x7fffffff];\n", "array size overflow")
    expect_err(
        "array_subscript_overflow",
        b"int a[0x100000000ULL];\n",
        "overflow in array size",
        ["-Vq8"],
    )
    expect_err("bitfield_incomplete_type", b"struct S { struct T x : 1; };\n", "illegal field-width")

    # 8. Debug symbol table (-g) long names, incomplete structs/enums, arrays in stab.c
    long_path = b"a" * 160 + b".c"
    expect_ok(
        "stab_long_anon_struct",
        b'# 1 "' + long_path + b'"\nstruct { int a; unsigned b : 3; } g;\n',
        ["-g"],
    )
    expect_ok(
        "stab_long_fwd_struct_and_enum",
        b'struct ' + b"S" * 60 + b" *ps; enum " + b"E" * 60 + b" *pe;\n",
        ["-g"],
    )
    expect_ok(
        "stab_enum_long_enumerator",
        b"enum E { " + b"V" * 60 + b" = 1 }; enum E e;\n",
        ["-g"],
    )
    expect_err(
        "stab_erroneous_array",
        b"void a[5];\n",
        "cannot construct array of void",
        ["-g"],
    )

    print(f"test-cemcom-hardening: {cases} cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
