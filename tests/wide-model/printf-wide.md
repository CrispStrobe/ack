# W4: bounded integer `printf` for wide C models

`printf-wide.py` compiles its C caller and ACK's real `printf`, `doprnt`,
`vfputc`, unbuffered `flushbuf` and `stdout` with ACK CPP/cemcom. The test
uses the LP64 and LLP64 compile descriptors. It also runs the full non-floating
formatter on LP64 with long long enabled. The full formatter links the actual
`icompute.c`; the lean LP64 build renders digits inline. In each model the
caller checks the `size_t` and `uintptr_t` typedefs by compatible redeclaration,
passes a top-bit-set value at packed offset 12, and checks the return count of
each call. The two `%d`s in each format detect argument cursor errors; the
synthetic pointer is only printed, never dereferenced.

The runner applies `printf-wide-lower.patch` in the artifact directory to the
pinned W1 lowerer (`1a6511483`, unchanged at `e723dbb72`). It retains W1's
fixed `(8,4,8,4)` call shape, stack checks and startup, adding only operations
needed to lower the new compiler output: 8-byte `sti`, the full formatter's
helper signatures, word arithmetic/comparison, void returns and immediate
inline `csa`/`csb` tables on byte values in `_vfprintf`. No W1 files are
modified. Clang/LLD or Zig assembles/links the AArch64 ELF above 4 GiB; `write`
and `_start` are syscall bridges. **The run executes ACK-origin native
AArch64 code through the W1 subset lowerer under QEMU, not C compiled by the
host, host libc formatting, ACK's general native backend/linker, or Windows.**
It does not qualify floating point, buffered I/O, other `z` conversions,
general native varargs or any wide interpreter opcode. `--link-only` and the
emission/typedef checks are separate controls, not runtime passes.

## Reproduce

Use a stage with the W4 cemcom (or pass `--cemcom <W4-cemcom>` to overlay just
that executable on the W1 stage) and a checkout of the W1 tests from
[`e723dbb72`](https://github.com/CrispStrobe/ack/tree/e723dbb72d1780b4fdfdd4f434882c77d4d55461):

```sh
w1=../ack-em44w-w1
stage=/path/to/w4/staging
for model in lp64 lp64-full llp64; do
  python3 tests/wide-model/printf-wide.py --staging "$stage" \
    --w1 "$w1/tests/wide-model/w1" --model "$model" --work ".obj/printf-$model"
done
```

For macOS, use the offline VM inputs and HVF wrapper documented in W1's
`README.md`. Pass `--qemu "python3 <w1>/qemu-vm.py --kernel ... --busybox ...
--qemu-user ... --system ..."` (use absolute paths). With Zig 0.15.2 pass
`--cc "<zig> cc -target aarch64-linux-musl" --ld "<zig> ld.lld"`; the direct
ELF link avoids Zig's C-driver link setup. Use a writable local Zig cache and
`--readelf /opt/homebrew/opt/llvm/bin/llvm-readelf` if LLVM is not on PATH.
To replay RED, extract the base formatter without editing the tree:

```sh
mkdir -p .obj/baseline
git show 930c8467a:lang/cem/libcc.ansi/core/printf/doprnt.c > .obj/baseline/doprnt.c
# Repeat lp64 and llp64 with new --work dirs and --formatter .obj/baseline/doprnt.c.
```

## Local receipts

- **RED, LP64:** unmodified ACK formatter ran under QEMU and exited 1, stderr
  empty: `-17|zu|-1985229329\n23|0x812345672468ace0|-72\n`. The `%d`
  after `%zu` read the low half of `size`; the existing `%p` output was already
  correct on this LP64 fixture. Initial RED: `.obj/lp-red2/`; exact runner
  replay: `.obj/red-final-lp64.log`.
- **RED, LLP64:** ACK CPP rejected unmodified `doprnt.c` with `garbage pointer
  size`. The caller and wrapper compiled; no baseline guest was produced.
  Initial RED: `.obj/red-llp64.log`; replay: `.obj/red-final-llp64.log`.
- **GREEN, LP64 lean, LP64 full, LLP64 full:** Linux user QEMU in the offline
  local AArch64 VM returned 0, stderr empty, with exact stdout in all three:
  `-17|17375808098319191535|51\n23|0x812345672468ace0|-72\n`.
  Each run recorded emitted EM, assembly, symbols and guest output under
  `.obj/receipt-<model>/` with `.obj/receipt-<model>.log` beside it.
- **Pointer truncation control:** narrowing only the second `printf`'s
  `ldr x2, [sp, #32]` to `ldr w2, [sp, #32]` in the LLP64 caller produced
  `23|0x2468ace0|-72` on the second line, unchanged first line and exit 2
  with empty stderr (`.obj/verified-llp64/pointer-truncated.*`).
- **Narrow controls:** baseline and candidate `doprnt.c` compiled as `-c.k`
  for stock EM22, EM24 and EM44 descriptors with floats off and on. Decoded EM
  was identical except for the source-length field in `mes 4`. On stock EM44,
  linking each float-enabled formatter object with `tests/win32/programs/printfmt.c`
  and running `em_int` gave exact expected output and exit 0, stderr empty.
  Artifacts: `.obj/narrow/`. The existing `c-llp64.py` emission suite and
  Windows cross-target Clang control also passed (not Windows execution).
