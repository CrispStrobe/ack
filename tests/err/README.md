# Error-reporting subset and regression scope

ACK provides `err`, `errx`, `warn`, and `warnx` from `<err.h>`. Each writes to
standard error and ends with a newline, including a null format. `err` and
`warn` append the message for the value of `errno` at function entry. A
non-null format separates that message with `: `; a null format emits only
the error message. `errx` and `warnx` omit the error message. Both `err`
functions always call `exit(status)`, including when the status is zero.

This is a **partial BSD-style interface**. ACK has no shared, portable
program-name hook, so these functions omit the usual program-name prefix.
The `verr`, `verrx`, `vwarn`, and `vwarnx` variants are not provided. Code
that depends on those APIs or exact BSD-prefixed diagnostics needs an
adapter. The reference behavior is described by the
[Linux man-pages project](https://man7.org/linux/man-pages/man3/err.3.html).
The availability of this header does not establish general BSD or POSIX
compatibility, nor runtime qualification on every ACK target.

## Checks

The fixture selects nine cases. The runner compares the complete stderr,
requires empty stdout, checks the exact exit status, and bounds each
compilation and execution at 60 seconds. Cases cover all four functions,
variadic arguments, zero and nonzero exit statuses, null formats, and empty
formats. A failure in any case fails the runner; substring checks cannot
hide extra output or a returning `err(0, ...)`.

```sh
python3 tests/err/check.py --native
python3 tests/err/check.py --ack .obj/staging/bin/ack --platform linux386 --runner qemu-i386
python3 tests/err/check.py --ack .obj/staging/bin/ack --platform linux68k --runner qemu-m68k
```

The native check builds the repository implementation and injects an `errno`
change after `vfprintf`, demonstrating that formatting cannot replace the
error being reported. UBSan runs on this adapter; it tests the algorithm,
not an ACK ABI. The target runner compiles at both default optimization and
`-O6`, giving eighteen execution checks per target. Logs are retained under
`.obj/c-runtime/<platform>/err/`; native logs use `native` as the platform.

Before the review repair, six native cases failed: the saved-error test,
both zero-status exits, the null `errx` newline, and two further errno
formatting cases. These checks reproduce the defects in PR #15's original
implementation rather than relying on a successful build.
