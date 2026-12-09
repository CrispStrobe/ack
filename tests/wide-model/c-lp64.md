# W4 first slice: ACK LP64 headers

`c-lp64.c` uses compile-time assertions against `<stddef.h>`, `<stdint.h>`
and `<limits.h>`: `int`, `long`, pointer, `size_t`, `ptrdiff_t` and `intptr_t`
widths, signedness of the three typedefs, and the integer limit values. The
host compiler uses its system headers; the ACK paths give the checkout's
real ANSI headers priority over the staged copy. A test-only EM entry calls
`main` and conveys its sum-of-widths result as the process status, with no
wide libc or optimizer-descriptor dependency.

## Local receipt

Base `6da3d9f70`; host Apple clang 17.0.0 on arm64 Darwin; W3b staging used
read-only, without rebuilding. From the W4 worktree:

```sh
stage=../ack-em44w-w3-preflight/.obj/w3b/staging
# Confirm that the staged limits.h is the old one, then replay RED (exit 1).
git show 6da3d9f70:lang/cem/libcc.ansi/headers/limits.h |
    cmp - "$stage/share/ack/include/ansi/limits.h"
python3 tests/wide-model/c-lp64.py --staging "$stage" \
    --headers "$stage/share/ack/include/ansi"
# GREEN with the checkout's headers (exit 0).
python3 tests/wide-model/c-lp64.py --staging "$stage"
python3 tests/wide-model/spec-check.py
python3 tests/wide-model/run.py --staging "$stage" --output .obj/c-lp64/em44-slice.json
python3 tests/wide-model/startup-stdout.py --staging "$stage" --workdir .obj/c-lp64/startup-stdout
```

The probe prints its artifact directory; `commands.log` contains each actual
subprocess invocation (from that directory), with phase stdout/stderr beside
it. Verbose `ack` logs include the actual CPP and cemcom flags.

| Path | Old headers (RED) | Checkout headers (GREEN) |
| --- | --- | --- |
| Host `cc`, LP64 | Pass, exit 44 | Pass, exit 44 |
| Stock `ack -mem44`, 4/4 | Pass, `mes 2,4,4`, exit 24 | Pass, `mes 2,4,4`, exit 24 |
| `ack -mem44 -Vl8.8p8.8`, expecting LP64 | Rejected: CPP still uses `p=4`, `l=4` | Same required rejection |
| Direct ACK CPP and cemcom, `w=4 p=8 l=8` | Rejected only `long_max`, `long_min`, `ulong_max` | Pass, `mes 2,4,8`, exit 44 |
| `ack -m<absolute path>/c-lp64.descr`, expecting LP64 | Same three long-limit failures | Pass, `mes 2,4,8`, exit 44 |

`-V` changes cemcom's `long` and pointer widths, but leaves the stock
platform's CPP macros untouched: only the three typedef widths and the
associated limits fail on that path; built-in `int`, `long` and pointer
widths and `INT_MAX` are already correct. The compile-only descriptor
selects the same model for both phases without changing the driver or
installing a platform. With matching widths, the remaining failure was
`limits.h` hard-coding 32-bit long limits. Only `LONG_MAX`, `LONG_MIN` and
`ULONG_MAX` now branch on `_EM_LSIZE == 8`; other models retain the previous
values and `stdint.h` needed no change.

The unoptimized 4/8 `.k` files decode correctly, but the bounded VM rejects
cemcom's unreachable `asp -4` fallthrough (`ASP requires whole-word caller
cleanup`). For execution only, the probe runs the compact module through
stock `em_opt -m10` before `em_ass --wide` and `em_int --wide-shared`. It
uses no EGO or VM change. The specification check and EM44 integer slice
passed; the existing bounded stdout gate passed 15/15 on the staged tools
and their staged headers.

This is a local LP64 header/compile checkpoint plus a bounded execution
witness, not the full W4 gate. It does not qualify formatted I/O, LLP64,
a wide libc, or native targets, and does not change the default C model.
