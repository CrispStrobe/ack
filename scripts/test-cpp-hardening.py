#!/usr/bin/env python3
"""Regression tests for hardened lang/cem/cpp.ansi preprocessor."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile


def run_cpp(cpp, args, *, stdin_bytes=None, cwd=None):
    return subprocess.run(
        [str(cpp), *args],
        input=stdin_bytes,
        cwd=cwd,
        capture_output=True,
        timeout=15,
    )


def check_clean(res, label):
    stderr = res.stderr.decode("latin1", errors="replace")
    if res.returncode < 0 or "Sanitizer" in stderr or "runtime error:" in stderr:
        raise AssertionError(f"{label}: crash or sanitizer error (rc={res.returncode}):\n{stderr}")
    return stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpp", type=Path, required=True)
    args = parser.parse_args()
    cpp = args.cpp.resolve()
    if not cpp.is_file():
        sys.exit(f"missing cpp.ansi binary: {cpp}")

    passed = 0

    def ok():
        nonlocal passed
        passed += 1

    with tempfile.TemporaryDirectory(prefix="ack-cpp-harden-") as tmp:
        work = Path(tmp)

        def run_src(label, src, extra_args=()):
            p = work / f"{label}.c"
            if isinstance(src, str):
                p.write_text(src, encoding="ascii")
            else:
                p.write_bytes(src)
            res = run_cpp(cpp, [*extra_args, str(p)], cwd=work)
            stderr = check_clean(res, label)
            stdout = res.stdout.decode("latin1", errors="replace")
            return res.returncode, stdout, stderr

        # 1. Exactly 256 nested #if blocks must succeed (indices 0..255), 257 must fail cleanly
        #    (previously 257 overflowed ifstack[256] by 1 byte!)
        rc, out, err = run_src("ifdepth-256", "#if 1\n" * 256 + "int ok;\n" + "#endif\n" * 256)
        assert rc == 0 and "int ok;" in out, (rc, err)
        ok()

        rc, out, err = run_src("ifdepth-257", "#if 1\n" * 257 + "int bad;\n" + "#endif\n" * 257)
        assert rc != 0 and "too many nested #if" in err, (rc, err)
        ok()

        # 2. Self-recursive #include must fail cleanly instead of overflowing svnestlevel[30]
        rec = work / "self.h"
        rec.write_text('#include "self.h"\n', encoding="ascii")
        rc, out, err = run_src("recursive-include", '#include "self.h"\n')
        assert rc != 0 and "too many nested #include" in err, (rc, err)
        ok()

        # 3. 31 formal parameters succeeds, 32+ formal parameters fails cleanly
        #    (previously 32+ overflowed formals[32] on the stack!)
        params31 = ",".join(f"p{i}" for i in range(31))
        args31 = ",".join(str(i) for i in range(31))
        rc, out, err = run_src("params-31", f"#define M({params31}) p0+p30\nint x = M({args31});\n")
        assert rc == 0 and "0+30" in out.replace(" ", ""), (rc, out, err)
        ok()

        params32 = ",".join(f"p{i}" for i in range(32))
        rc, out, err = run_src("params-32", f"#define M({params32}) p0\n")
        assert rc != 0 and "too many formal parameters" in err, (rc, err)
        ok()

        params40 = ",".join(f"p{i}" for i in range(40))
        rc, out, err = run_src("params-40", f"#define M({params40}) p0\n")
        assert rc != 0 and "too many formal parameters" in err, (rc, err)
        ok()

        # 4. Leading and trailing ## operator (previously leading ## caused ASan heap-buffer-underflow!)
        rc, out, err = run_src("leading-paste", "#define BAD ## x\nBAD\n")
        assert rc != 0 and "illegal use of ## operator" in err, (rc, out, err)
        ok()

        rc, out, err = run_src("leading-paste-fn", "#define BAD(a) ## a\nBAD(1)\n")
        assert rc != 0 and "illegal use of ## operator" in err, (rc, out, err)
        ok()

        rc, out, err = run_src("trailing-paste", "#define BAD(a) a ##\nBAD(1)\n")
        assert rc != 0 and "illegal use of ## operator" in err, (rc, out, err)
        ok()

        # Valid ## and # still work
        rc, out, err = run_src(
            "valid-paste-stringify",
            "#define CAT(a,b) a ## b\n#define STR(x) #x\nint CAT(foo,bar) = 1;\nchar *s = STR(hello   world);\n",
        )
        assert rc == 0 and "foobar" in out and '"hello world"' in out, (rc, out, err)
        ok()

        # 5. Unterminated string with trailing backslash in #define (previously stored EOI=-1 as FORMALP|127!)
        rc, out, err = run_src("define-unterm-bs-eof", b'#define S "abc\\')
        ok()

        rc, out, err = run_src("define-unterm-expand", '#define S "unterminated\nS\n')
        assert rc != 0 and "unterminated string" in err, (rc, out, err)
        ok()

        rc, out, err = run_src("define-unterm-bs-expand", '#define S "abc\\\nS\n')
        ok()

        # 6. #pragma edge cases: at EOF, trailing slash, long pragma with escapes (previously heap overflow / hang)
        rc, out, err = run_src("pragma-eof", b"#pragma pack(1)")
        assert rc == 0 and "#pragma pack(1)" in out, (rc, out, err)
        ok()

        rc, out, err = run_src("pragma-trailing-slash", "#pragma foo/\nint after_pragma;\n")
        assert rc == 0 and "#pragma foo/" in out and "int after_pragma;" in out, (rc, out, err)
        ok()

        # Hit exact ITEXTSIZE=16 boundary with 2-byte escape/slash writes
        rc, out, err = run_src("pragma-boundary-slash", "#pragma " + "a" * 7 + "/b\nint x;\n")
        assert rc == 0 and "#pragma " + "a" * 7 + "/b" in out, (rc, out, err)
        ok()

        rc, out, err = run_src("pragma-boundary-quote", '#pragma "' + "a" * 6 + '\\x"\nint x;\n')
        assert rc == 0 and "int x;" in out, (rc, out, err)
        ok()

        rc, out, err = run_src("pragma-comment", "#pragma foo /* comment */ bar\nint x;\n")
        assert rc == 0 and "#pragma foo  bar" in out and "int x;" in out, (rc, out, err)
        ok()

        # 7. #if integer literals: unsigned max, overflow, hex, octal, long hex char escape
        #    (previously signed long overflow under UBSan and octal accepted '8'!)
        rc, out, err = run_src(
            "if-int-limits",
            "#if 0xffffffffUL == 4294967295UL\nint u32_ok;\n#endif\n"
            "#if 0x7fffffffL > 0\nint s32_ok;\n#endif\n"
            "#if 0xffffffffffffffffUL > 0UL\nint u64_ok;\n#endif\n"
            "#if 999999999999999999999999999999 > 0 || 1\nint ovfl_ok;\n#endif\n"
            "#if '\\x123456789abc' == 0xbc || '\\x123456789abc' == -68\nint hexesc_ok;\n#endif\n",
        )
        assert rc == 0 and "u32_ok" in out and "s32_ok" in out and "ovfl_ok" in out and "hexesc_ok" in out, (
            rc,
            out,
            err,
        )
        assert "overflow in constant" in err, err
        ok()

        # Octal literal must not accept '8' as an octal digit
        rc, out, err = run_src("if-octal-8", "#if 08 == 8\nint bad;\n#endif\n")
        assert rc != 0, (rc, out, err)
        ok()

        # 8. EOF inside character constant and directive skip (previously hung forever!)
        rc, out, err = run_src("eof-char-const", b"#if 'a")
        assert rc != 0, (rc, out, err)
        ok()

        rc, out, err = run_src("eof-define-bad-params", b"#define F(1")
        assert rc != 0, (rc, out, err)
        ok()

        rc, out, err = run_src("eof-blank-P", b"   \n", extra_args=("-P",))
        assert rc == 0 and out.strip() == "", (rc, out, err)
        ok()

        # 9. CLI options: huge -M (previously signed int overflow), non-ASCII -- option (OOB options[128]),
        #    many -I flags (uninitialized inctable[2] + realloc growth)
        rc, out, err = run_src("opt-huge-M", "int x;\n", extra_args=("-M999999999999999999",))
        assert rc == 0 and "maximum identifier length" in err, (rc, out, err)
        ok()

        p_ok = work / "opt_hi.c"
        p_ok.write_text("int ok;\n", encoding="ascii")
        res = run_cpp(cpp, [b"---\xff", str(p_ok)], cwd=work)
        check_clean(res, "opt-non-ascii")
        assert res.returncode == 0, res
        ok()

        many_I = [f"-I{work / f'inc{i}'}" for i in range(15)]
        rc, out, err = run_src("opt-many-I", "int ok;\n", extra_args=tuple(many_I))
        assert rc == 0 and "int ok;" in out, (rc, out, err)
        ok()

        # 10. Zero-arg function-like macro and unexpanded function-like macro (leak fixes)
        rc, out, err = run_src(
            "fn-macro-zero-and-bare",
            "#define ZERO() 42\n#define ONE(x) (x)\nint a = ZERO();\nint b = ONE;\n",
        )
        assert rc == 0 and "42" in out and "int b = ONE;" in out, (rc, out, err)
        ok()

        # 11. Unterminated macro call (early exit in getactuals without leak/crash)
        rc, out, err = run_src("unterm-macro-call", "#define F(a,b) (a+b)\nF(1,2\n")
        assert rc != 0, (rc, out, err)
        ok()

    print(f"test-cpp-hardening: {passed} cases passed")


if __name__ == "__main__":
    main()
