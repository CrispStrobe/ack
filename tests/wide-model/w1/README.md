# EM44W W1: native pointer, mixed-varargs and ACK stdio slices

**W1 execution gate, not toolchain qualification.** ACK compiles both `hello.c` and the separately
archived `message.c` to compact 4/8 EM. `em_decode` supplies the textual input
to a disposable AArch64 lowerer. Clang's assembler and LLD consume the generated
assembly, not the C sources. Only `_start` and the Linux `write`/`exit` syscall
bridge are handwritten. The archive contains one ACK-origin 4/8 EM module,
not a wide build of ACK libc. The separate `varargs.c` probe is also built
from ACK EM; it uses ACK's `<stdarg.h>` and returns a result via `_start`.
It does not link `printf` or have a handwritten variadic callee.

## Reproduce

From the repo root, with the ordinary staged compiler, decoder and assembler:

```sh
python3 tests/wide-model/w1/run.py --staging .obj/full/staging --work .obj/w1-front
```

If these are not staged, on macOS with GNU make, Lua, Ninja and `uv` installed:

```sh
mkdir -p .obj/full/tmp
uv pip install --target .obj/full/py libconf==2.0.1
TMPDIR="$PWD/.obj/full/tmp" PYTHONPATH="$PWD/.obj/full/py" \
  gmake OBJ=.obj/full PREFIX="$PWD/.obj/full/staging" LUA=lua \
    NINJA='ninja -j8' AB_SANDBOX=no +common plat/em44/+bootstrap +em-interpreter
```

Use a **new** `--work` directory each time. The frontend check expects the default
`-mem44 -c.k` to emit `mes 2,4,4` and `-Vl8.8p8.8` to emit `mes 2,4,8`.
It also checks the widths of the pointer return, `ads`, and call cleanup. The
wrong C width fails the pointer-size assertion; existing `em_ass` on the 4/8
`.k` exits 1 with `Illegal pointer size`. The frontend also checks the 4/8
mixed-varargs callee and call cleanup and prepares a wrong-stride EM control.

On Linux with Clang/LLD, `llvm-ar`, `llvm-readelf`, and `qemu-aarch64` on PATH:

```sh
python3 tests/wide-model/w1/run.py --staging .obj/full/staging \
  --work .obj/w1-native --native
```

`--link-only` is an alternative for inspecting ELF output, **not** an execution
receipt. Both native modes check the `.o` has `R_AARCH64_ABS64 w1_bytes + 1`,
link `message.o` through the archive (not directly), and verify the linked
8-byte slot contains that full symbol plus addend. The library then loads the
slot, adds one (`ads 8`), returns the resulting pointer, and the caller passes
it to `write`. The control changes only the slot load from `ldr x9` to
`ldr w9`; both ELFs retain the same relocated 8-byte slot. The low alias is
unmapped. Expect the good case to write `hello EM44W\n` and return the byte count
(exit 12); expect the truncated case to write nothing and exit 242 (low byte
of the Linux `-EFAULT` result).

The same native run checks the mixed-varargs probe and two controls, each
with `w1_vararg_bytes` linked above 4 GiB. All three must have empty stdout
and stderr. Correct code exits 0. Changing both `va_arg(char *)` stride
constants from 8 to 4 keeps the pointer load at its original address but
makes the next `int` read the high word of that pointer (exit 1). Narrowing
only the caller's varied-pointer load (`x2` to `w2`) leaves the named pointer
and both integers intact but loses the varied pointer's high word (exit 1).

### macOS: run Linux user QEMU in an offline AArch64 guest

`qemu-vm.py` boots an AArch64 Linux kernel in `qemu-system-aarch64` with a small
local initramfs containing static AArch64 BusyBox and **Linux `qemu-aarch64`**.
The guest runs that `qemu-aarch64` on the ELF and reports its actual stdout,
stderr and exit status. No networking, installed VM, guest disk, or root is
needed. The working local inputs were Zig 0.15.2 (as assembler/linker), Alpine
v3.23 `releases/aarch64/netboot/vmlinuz-virt`, `main/aarch64/busybox-static-1.37.0-r31.apk`
(extract `bin/busybox.static`), and `community/aarch64/qemu-aarch64-10.1.5-r0.apk`
(extract `usr/bin/qemu-aarch64`). Alpine package URLs may rotate; use the
corresponding current versions from the `main` and `community` indices at
`https://dl-cdn.alpinelinux.org/alpine/v3.23/`. The kernel and both executables
are inputs, not checked-in artifacts.

Example with the above paths and a Homebrew LLVM install:

```sh
export ZIG_LOCAL_CACHE_DIR="$PWD/.obj/w1-tools/zig-cache"
export ZIG_GLOBAL_CACHE_DIR="$PWD/.obj/w1-tools/zig-global-cache"
vm="$PWD/.obj/w1-vm"
python3 tests/wide-model/w1/run.py --staging .obj/full/staging \
  --work .obj/w1-receipt --native \
  --cc "$PWD/.obj/w1-tools/zig-aarch64-macos-0.15.2/zig cc -target aarch64-linux-musl" \
  --ar /opt/homebrew/opt/llvm/bin/llvm-ar \
  --readelf /opt/homebrew/opt/llvm/bin/llvm-readelf \
  --qemu "python3 $PWD/tests/wide-model/w1/qemu-vm.py --kernel $vm/vmlinuz --busybox $vm/root/bin/busybox.static --qemu-user $vm/root/usr/bin/qemu-aarch64"
```

## Local receipt

On macOS with QEMU system 11.0.2, Alpine `qemu-aarch64` 10.1.5-r0, Zig
0.15.2, and LLVM tools 23.1.6, the above command passed. `w1_bytes` was at
`0x100000158`; both images held `59 01 00 00 01 00 00 00` at `w1_slot`
(`0x100020220`). Linux user QEMU returned 12 and `hello EM44W\n` for the wide
load, and 242 with empty stdout/stderr for the single-instruction truncation.
`tests/wide-model/spec-check.py` (including `RELO8=24`) and the existing EM44
`tests/wide-model/run.py` also passed on the same staging build.

For the mixed-varargs slice, the old lowerer failed on the actual `pro
$w1_mixed,24` before any guest run. After lowering, Linux user QEMU reported
the three statuses above with `w1_vararg_bytes` at `0x100000120`. On the
loaded macOS host some TCG boots timed out; the successful receipt used
the runner's `--system` option with a local wrapper that invoked
`qemu-system-aarch64 -accel hvf` and replaced `-cpu cortex-a57` with
`-cpu host`. Only the outer guest used HVF; execution inside it was still
through Linux `qemu-aarch64`.

## What the C emission says about the ABI

`stdarg.h` defines `va_list` as `char *` and `__vasz` rounds the size of
each argument up to `sizeof(int)`, not the C alignment of its type.
This is ordinary C macro expansion, not a compiler builtin. The probe
emits `mes 9,8` for the named pointer only; the call pushes arguments in
reverse order and emits `asp 24` for the *entire* argument area. `lal 0;
adp 8` starts the list just after the named pointer. Each `va_arg` emits
cursor update and subtraction (`ads 8`, with `ngi 8` for the subtraction)
and then `loi 4` or `loi 8` according to the requested type.

| Argument | EM offset | Bytes | Linux AAPCS64 call register |
| --- | ---: | ---: | --- |
| named pointer | 0 | 8 | `x0` |
| varied `int` | 8 | 4 | `w1` |
| varied pointer | 12 | 8 | `x2` |
| varied `int` | 20 | 4 | `w3` |

There is **no hole at EM offset 12**: the second pointer is not
8-byte-aligned. The lowerer keeps existing 16-byte-aligned native eval
slots, marshals the known call shape to GP registers, and spills the
four registers into a separate, densely packed callee frame area for
ACK `va_list`; frame padding sits outside the logical argument bytes.
The generated pointer load/store can be unaligned on normal Linux AArch64
memory. As an independent check, Clang `-target aarch64-linux-gnu
-ffreestanding -O0 -S varargs.c` used the same argument registers but its
native variadic callee saved GP arguments at **8-byte spacing**, with its
own GP/vector save areas and stack overflow cursor. That `va_list` is not
interchangeable with ACK's. `mes 9` does not encode the varied suffix;
arbitrary tail types, stack-passed arguments and FP/vector arguments are
not supported. An ACK-internal general convention can pack at the caller
(where the full widths are known); an arbitrary AAPCS64 register dump
does not supply that information.

## Boundary and verdict

The lowerer accepts only decoded `mes 2,4,8`, the data records used here,
and named procedures with known scalar signatures. Joins must have the same
stack widths on every edge; back edges are allowed only in the formatter
procedures and must match the already validated loop header. The only
indirect call shape supported is the formatter's `int (*put)(int)` hook.
No arbitrary argument shapes, aggregates, recoverable EM traps, or floating
point. This path emits
ELF relocations through an external assembler; it does not implement ACK
`RELO8`, change existing width guards, or qualify ACK object/loadfile support.

### ACK `printf` forwarding (diagnostic only)

`run.py` compiles an ACK C caller (`printf-call.c`) and six unmodified ACK
stdio units, with floats and buffering disabled. The native probe lowers actual
ACK `printf.c` and `stdout.c`. It does **not** link host libc. Its handwritten
`printf-sink.S` is a temporary `_vfprintf` replacement, not a formatter:
it checks the format and `%s` addresses, reads a byte from the high `%s`
pointer, checks the preceding and following ints in the packed `va_list`, and
checks that the stream and function-pointer globals contain the full addresses
of `__stdout` and the diagnostic `_vfprintf_putc` placeholder. The diagnostic
returns 37 to verify return-value forwarding; it writes nothing.

The native driver verifies the format, `%s` data, stream, hook and both
global slots are above 4 GiB in every printf probe ELF. It requires these
statuses, all with empty stdout and stderr:

| ELF | Exit | Purpose |
| --- | ---: | --- |
| `printf-forward.elf` | 37 | Real wrapper sets globals and forwards `format, ap` |
| `printf-wrong-start.elf` | 72 | Changing only `va_start` adjustment from 8 to 12 breaks the first int |
| `printf-truncated.elf` | 73 | Narrowing only the caller's varied-pointer register load loses the high word |

Local receipts: `.obj/w1-printf-forward-red.log` failed before lowering the
wrapper (`pro $printf,12`); `.obj/w1-printf-forward-native.log` passed all
three cases and the unchanged pointer and varargs regressions. For that run,
add `--system "$PWD/.obj/w1-va-hvf"` to the `qemu-vm.py` invocation above.

### Real unbuffered stream path (still diagnostic)

A second build of the same diagnostic calls the installed `_doprnt_put`
function pointer with the byte it read from the high `%s` pointer. This
variant links ACK-origin `vfputc.c`, unbuffered `flushbuf.c`, and `stdout.c`.
The only `write` implementation is the Linux syscall bridge `write.s`; it
does not format or choose the byte. The stream diagnostic exercises the
actual ACK `putc` macro, `__flushbuf`, and `ferror`. It does not format the
integers or scan the format string. `_vfprintf` and `_doprnt_put` storage
still come from the diagnostic rather than `doprnt.c`.

| ELF | Exit | Exact stdout | Purpose |
| --- | ---: | --- | --- |
| `printf-stream.elf` | 37 | `w` (no newline) | Byte travels through the real ACK output hook and stream to Linux `write` |
| `printf-stream-bad-fd.elf` | 77 | empty | Changing only `__stdout`'s fd to 65535 causes `write` to fail and ACK's `ferror` to report it |

Both cases require empty stderr. There are also two link-only lowerer
controls: a mismatched stack join and a backward branch in mutated
`flushbuf.em` must fail explicitly. The stream RED receipt
`.obj/w1-printf-stream-red.log` failed on `pro $_vfprintf_putc,0`;
`.obj/w1-printf-final.log` is the final offline native suite receipt.

### Real integer-conversion dependency (not the format parser)

An independent ACK C caller links the unmodified ACK `icompute.c` and the
existing `w1_write` syscall bridge. It feeds decimal `137`, hexadecimal
`0xf123456789abcdef` (top bit set), and zero with a minimum of three digits
through `_i_compute`. It chains the returned pointers into a writable
buffer verified above 4 GiB and checks the final pointer before writing.
The exact stdout is `137f123456789abcdef000` (no newline), exit 22, empty
stderr. Changing only the zero-quotient precision comparison from
`nrdigits > 1` to `nrdigits > 3` loses the padding; the endpoint check
then gives exit 91 with no output. This runs ACK's recursive digit
algorithm, not the formatter's format scan or stream path.

Local RED was `icompute.em: pro $_i_compute,4` (`.obj/w1-icompute-red.log`);
the full native receipt is `.obj/w1-icompute-green.log`, using the macOS
command above with `--system "$PWD/.obj/w1-va-hvf"` on the VM runner.

### Real integer-only formatter (W1 execution gate)

The production C sources are unmodified. The native runner builds
`libw1stdio.a` from separately lowered ACK 4/8 EM modules (`printf`,
`doprnt`, `vfputc`, `flushbuf`, `stdout`). The emitted `doprnt.em` uses the
lean formatter's own digit loop; `_i_compute` is tested independently and
is **not** linked into these images. The formatter's `cai` invokes the
actual ACK output hook above 4 GiB, which drives unbuffered `putc`; only
startup and the syscall bridges are handwritten. No host libc or diagnostic
sink is linked. The format, `%s` data, formatter, stream and hook are all
checked above 4 GiB. The combined hello/printf test also extracts the
relocated pointer from `libmessage.a` in the same ELF.

| ELF | Exit | Exact stdout (stderr empty) |
| --- | ---: | --- |
| `printf-real.elf` | 12 | `137 wide 42\n` |
| `printf-real-fields.elf` | 12 | `hello EM44W\n-0137 wi -1\n` (width, string precision, signed short) |
| `printf-real-bad-fd.elf` | 255 | empty (ACK returns `-1` on write error) |

The malformed-loop control adds one EM word just before a real `put_n`
back edge and must be rejected with `branch stack mismatch`; the original
`flushbuf` controls still run. The RED receipt `.obj/w1-doprnt-red.log`
failed on `inp $gnum`. The final native receipt is
`.obj/w1-doprnt-final.log`, using the macOS runner above with
`--system "$PWD/.obj/w1-va-hvf"` and `--work .obj/w1-doprnt-final`.

**Verdict: go on W1 execution feasibility.** Exact formatted output and
high-address relocation now run together using an archive of ACK-origin
4/8 EM lowered to ELF. Keep 8–12 engineer-weeks as an unvalidated planning
range: this shows the packed ABI and lean formatter do not require a C
runtime rewrite, but does not measure ACK's wide object/linker, optimizer,
or backend work. W2 authorization and the formal roadmap/estimate decision
remain separate. No production wide runtime or general printf ABI is qualified.

#### Inspect the original emitted EM

From the repo root, emit the narrowest observed runtime closure (float
formatting and buffering disabled; the source files are unmodified):

```sh
(
  set -e
  root=$PWD
  mkdir .obj/w1-printf-em
  cd .obj/w1-printf-em
  export ACKDIR="$root/.obj/full/staging" TMPDIR="$PWD"
  for unit in core/printf/{printf,doprnt,icompute,vfputc} sys/stdio/{flushbuf,stdout}; do
    name=${unit##*/}
    "$ACKDIR/bin/ack" -mem44 -c.k -Vl8.8p8.8 \
      -DACKCONF_WANT_STDIO_FLOAT=0 -DACKCONF_WANT_STDIO_BUFFERING=0 \
      "$root/lang/cem/libcc.ansi/$unit.c" -o "$name.k"
    "$ACKDIR/lib/ack/em_decode" "$name.k" > "$name.em"
  done
)
```

All six units emit `mes 2,4,8`. `printf.em` has `lal 0; adp 8` for
`va_start`, then passes two 8-byte parameters to `_vfprintf`. `stdout.em`
contains consecutive writable `con` records (four words plus two 8-byte
null pointers). `doprnt.em` has no call to `_i_compute`: signed and unsigned
integer conversions, width/precision scans, and loops live in this EM unit.
