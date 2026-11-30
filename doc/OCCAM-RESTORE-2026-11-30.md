# Occam restoration: four Linux targets qualified

The historical Occam frontend now builds with ACK's normal strict host compiler
flags. The restored driver route is `.ocm` → `lib/ack/em_occam`, with
`share/ack/<target>/liboccam.a` for `linux386`, `linux68k`, `linuxmips` and `linuxppc`, and headers in
`share/ack/include/occam`.

The qualification executes Linux i386, 68k, MIPS and PPC binaries under `qemu-i386`,
`qemu-m68k`, `qemu-mipsel` and `qemu-ppc` at `-O0` and `-O1`. Each target passes
the same 42 controls; Linux68k has four additional range-check ABI controls:

| Controls | Evidence |
| --- | --- |
| 18 successful executions | Console, 32-bit arithmetic, nested parallel groups and replicated `ALT`, byte/word-array channels, strings, array copies, file round trips, and the original printing, ten-stage copy, 26-process character pipeline, and matrix multiplication examples |
| 4 runtime failures | Array bounds and deadlock produce their expected diagnostic and abnormal termination |
| 4 empty-pipe selections | An unreadable external input yields to another process; both blocking and nonblocking inherited descriptor flags are preserved |
| 2 terminal executions | A real pseudo-terminal enters `RAW` cbreak mode and returns to canonical echo mode under `TEXT` |
| 14 compile rejections | Malformed syntax, zero remainder divisor, invalid constant shift, overlong/combined strings, oversized local arrays, and unimplemented `PORT` syntax |

The historical examples retain their original source. Expected output is
independent of the emitted instructions. The matrix example computes a 2×2
matrix/vector product plus an offset, and the pipeline transforms 32 `a` bytes
into one `f` byte. Arithmetic controls include signed extrema, host-independent
constant wrapping, division/remainder signs, and a replicator that crosses the
signed boundary.

Clean native qualification at source `685209a10586f972179047c662d281e9d32d5b68`
is retained in `doc/audit/2026-11-30/occam-linux/qualification.json` and its
per-target receipts: **172 Occam controls** (42 each on i386, MIPS and PPC;
46 on 68k), plus 36 Fortran runtime, four MIPS frexp, four conversion and two
existing C setjmp controls. The records bind fixture, compiler, runtime and
emulator bytes; final integrated Wasm package qualification remains separate.

## Native/WASM frontend parity

`tests/wasm/occam-host.mjs` directly executes the native frontend and the actual
`stage-occam.wasm` module. Eleven controls passed on a standalone stage built
from the native build's dependency closure with the production Emscripten link
flags: 94 C objects were compiled using Emscripten 4.0.23, with two build jobs.

Five successful cases require byte-for-byte identical compact EM: hello,
signed 32-bit boundaries, arrays and adjacent strings, nested `PAR`/replicated
`ALT`/channels, and literals with leading zeros. Six rejection cases cover bad
syntax, positive and negative decimal overflow, a very wide decimal literal,
and two over-wide hexadecimal literals. Both hosts must exit normally with a
nonzero status and the expected diagnostic; crashes, aborts, and timeouts fail
the control. Each Wasm case uses a fresh worker with a 15-second deadline,
bounded worker memory, and a 1 MiB output limit. The native process has the same
deadline and output limit. The gate records hashes of the frontend, module,
Wasm binary, harness, sources, and compact-EM output; it validates package
manifest entries when a manifest is present.

The literal checks retain valid decimal `-2147483648` and hexadecimal
`#ffffffff`, while rejecting positive `2147483648`, negative `-2147483649`,
and hexadecimal values wider than 32 bits. Arithmetic on valid constants
continues to use target-width wrapping. The two include-free host fixtures also
execute successfully on Linux/i386: the integer fixture prints `OK\n`, and the
channel fixture prints `ABCD\n`.

```sh
node tests/wasm/occam-host.mjs --package .obj/wasm/package \
  --native-occam .obj/wasm/native/staging/lib/ack/em_occam \
  --output .obj/wasm/occam-host
```

The retained standalone-stage evidence is in
`doc/audit/2026-11-30/occam/host-qualification.json`, with build identity in
`host-build.json`. Final package and browser qualification remains a separate
integration gate.

The frontend repairs include modern prototypes, real variadic diagnostics,
explicit local types, the broken `TRUE` keyword table entry, owned lexer string
storage, deterministic target-width constant folding, and nonzero status on
syntax recovery. No warning-suppression escape is added to its build rule.

Additional regressions exposed by execution are repaired. Dynamic subscripts
now emit explicit range checks and immutable array descriptors, so nested
index expressions cannot overwrite one another's bounds. The previous
out-of-bounds fixture continued to exit 77; it now reports the array error.
Replicators count iterations independently of a possibly wrapping index; the
three-iteration signed-boundary fixture previously failed with exit 99.
`decout` keeps the magnitude negative while formatting, so `-2147483648` is
printed correctly. Target frame sizes and combined strings are checked before
host arithmetic can overflow or length fields can wrap.

The runtime retains the original stack-copy coroutine implementation. The
Linux adapter replaces obsolete `sgtty` and alarm-based reads with Linux
`fcntl` nonblocking reads and the kernel terminal-control ABI. It preserves
descriptor flags, supports buffered read-ahead and EOF, and yields to other
Occam processes while an external input is unavailable. File opening copies
Occam strings rather than modifying read-only constants; file-slot exhaustion
and invalid closes are checked. PPC uses its own kernel termios layout, terminal
ioctl numbers, control-character indexes, and flag bits. These definitions are
derived from the [Linux v6.12 PPC termbits header](https://github.com/torvalds/linux/blob/v6.12/arch/powerpc/include/uapi/asm/termbits.h),
[ioctl encoding](https://github.com/torvalds/linux/blob/v6.12/arch/powerpc/include/uapi/asm/ioctl.h),
and [terminal requests](https://github.com/torvalds/linux/blob/v6.12/arch/powerpc/include/uapi/asm/ioctls.h).
MIPS has distinct nonblocking and terminal request values, a 23-character termios
array, and a different `VMIN` index, from the corresponding
[MIPS termbits](https://github.com/torvalds/linux/blob/v6.12/arch/mips/include/uapi/asm/termbits.h),
[ioctls](https://github.com/torvalds/linux/blob/v6.12/arch/mips/include/uapi/asm/ioctls.h),
and [fcntl](https://github.com/torvalds/linux/blob/v6.12/arch/mips/include/uapi/asm/fcntl.h) headers.

The MIPS portability probe first linked and executed hello, but the channel
fixture crashed after its first coroutine resume. MCG had ignored EM `mes 11`,
the dangerous-procedure/nonlocal-goto marker, while the NCG backend honors it.
Consequently stack-copy routines did not save their callers' nonvolatile
registers. MCG now preserves the complete register set in a fixed declaration
order for every dangerous routine, so one such routine can restore another's
saved frame. The MIPS scalar `r17` physical name also agrees with its `r17r18`
pair. The 42 Occam controls, both optimization levels of the existing C
`setjmp` platform fixture, the MIPS conversion/frexp gates, and all 18 LinuxMIPS
Fortran runtime controls pass with that repair.

Linux68k initially executed hello but stopped with `SIGILL` at the first dynamic
array check in the channel fixture. The emitted `CMP2.L` opcode is valid 68020
code. [QEMU 10.0's m68k translator](https://github.com/qemu/qemu/blob/v10.0.0/target/m68k/translate.c)
implements the trapping `CHK2` variant and explicitly rejects the nontrapping
`CMP2` extension. Linux68k now selects a software `RCK` helper using signed
comparisons, preserving the EM ignore mask, returning trap handler, checked value
and stack layout. Other platform configurations retain their existing lowering.
`tests/occam/range-abi.e` verifies both signed 32-bit endpoints, inclusive bounds,
six returning ERANGE traps, an ignored trap, and deliberately wrong expectations
at both optimization levels. Linux68k passes these four controls, all 42 Occam
controls, and all 18 of its Fortran runtime controls.

Run the current controls after a native build that includes the targets:

```sh
python3 scripts/test-occam-runtime.py \
  --staging .obj/wasm/native/staging --output .obj/occam-runtime
python3 scripts/test-occam-runtime.py --target linuxppc \
  --staging .obj/wasm/native/staging --output .obj/occam-runtime-ppc
python3 scripts/test-occam-runtime.py --target linuxmips \
  --staging .obj/wasm/native/staging --output .obj/occam-runtime-mips
python3 scripts/test-occam-runtime.py --target linux68k \
  --staging .obj/wasm/native/staging --output .obj/occam-runtime-68k
```

The canonical WASM matrix fixtures are `tests/occam/hello.ocm`, with stdout
`ACK\n`, and `tests/occam/channels.ocm`, with stdout `100000\nABCD\n`. The
frontend stage is `stage-occam`, mapped to `/ack/lib/ack/em_occam`; its native
build artifact is `lang/occam/comp/+em_occam/em_occam`. It reads source from
stdin and writes compact EM to stdout. For these 32-bit Linux targets its arguments are
`-Vw4p4l4 <source-name>`. Sources using `#include` need the normal ACK
preprocessor with `-I/ack/share/ack/include/occam`.

This qualification does not establish browser API execution,
execution on physical i386/68k/MIPS/PPC hardware, or runtime support on other platforms.
Those targets need their own channel adapter and coroutine/EM ABI evidence.
Historical `ALLOCATE`, `LOAD`, `PLACED`, and `PORT` syntax remains unimplemented
in the supplied grammar. This is the supplied historical Occam dialect, not an
implementation of later Occam 2 or occam-pi language extensions. Other target
runtimes remain unqualified; the build exports `liboccam.a` for the four Linux targets.

## Remaining platform boundaries

The portability probe enabled the three other Linux routes and executed the full
suite before expanding support. The Linux adapter does not directly fit the
other 17 catalog targets. These are restoration tasks, not claims that Occam is
impossible on those processors:

| Targets | Concrete adapter or runtime work still needed |
| --- | --- |
| `minix68k` | Its runtime supplies `fcntl` and legacy `sgtty` control in `plat/minix68k/libsys`, but uses Minix message calls and `TIOCGETP`/`TIOCSETP`, not Linux syscalls/termios. A Minix adapter and execution checks for its 16-bit-word/32-bit-pointer coroutine frames are needed. |
| `osx386`, `osxppc` | Darwin has its own terminal ABI and `O_NONBLOCK=0x0004`; the current platform runtime exports `ioctl` but no `fcntl` wrapper. Both require a Darwin adapter and execution environment. |
| `pdpv7` | The V7 runtime has legacy `ioctl`/`gtty`, but no POSIX `fcntl` nonblocking route. File readiness and the 16-bit stack/data model need a real implementation and validation. |
| `em22`, `emvm` | The maintained EM monitor returns `ENOTTY` for ioctl and has no fcntl monitor operation. Cooperative file readiness and the 16-bit monitor/coroutine interface need an explicit implementation. |
| `rpi` | The board supplies UART polling (`_sys_rawpoll` and `select`), but no Linux descriptor/termios interface. Its file-channel mapping, RAW/TEXT behavior and coroutine execution require a board adapter and target evidence. |
| `cpm`, `msdos86`, `msdos386`, `pc86`, `z80bench` | Console and file I/O use platform services rather than the Linux descriptor/termios ABI. They need concrete readiness and mode adapters plus coroutine tests in those execution environments. |
| `mcs51`, `stc12`, `stc15`, `stc15w`, `stc89` | A board channel adapter and the separate 8051 hardware return-stack preservation used by the restored Modula-2 runtime must be implemented for Occam, followed by complete linked-image and live process-stack capacity measurements. |

No Occam image-capacity claim is made for these 17 targets: no complete Occam
runtime image was built for them in this bounded Linux portability probe.
