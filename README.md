# Amsterdam Compiler Kit (ACK) — CrispStrobe fork

ACK is a retargetable compiler toolchain for classic machines, microcontrollers
and modern hosts. Its C, Pascal, Modula-2, BASIC, Fortran, Occam and Algol 68
frontends use EM, a common intermediate language. ACK can link EM programs for
an interpreter or compile them to machine code. Not every language has a runtime
on every target.

## Run your first program

From the repository root, follow the [Linux build guide](doc/WORKFLOWS.md#build-on-linux)
or [install a native SDK](doc/RELEASING.md). The examples use a POSIX
installation with the full EM interpreter. For an extracted SDK, set
`ACKDIR` to the absolute directory containing `bin/ack` instead of the
staging path below.

On Linux x86-64, run `"$ACKDIR/bin/ack-check-runtime"` after extracting a
verified SDK. This Python 3 command checks the compiler stages as well as
the driver. If an EGO stage reports a missing library, install the matching
libconfig runtime before compiling at `-O2` or higher. Older archives
without the checker may need `libconfig.so.9` even when `ack --version`
works. See [Linux runtime requirements](doc/RELEASING.md#linux-runtime-requirements).

```sh
export ACKDIR="$PWD/.obj/staging"
"$ACKDIR/bin/ack" --version
mkdir -p .obj/demo
(
    cd .obj/demo
    "$ACKDIR/bin/ack" -mem44 -O1 ../../examples/brickwright/smoke.c -o smoke.out
    "$ACKDIR/lib/ack/em_int" smoke.out
    "$ACKDIR/bin/ack" -mem44 -O1 ../../tests/ego/mul.p -o pascal.out
    "$ACKDIR/lib/ack/em_int" pascal.out
    "$ACKDIR/bin/ack" -mem44 -O1 ../../tests/ego/mul.mod -o modula.out
    "$ACKDIR/lib/ack/em_int" modula.out
)
```

After the version line, expect `ACK smoke ok`, `126` and `126` on separate
lines. ACK selects C, Pascal or Modula-2 from the file extension.
`-mem44` selects a machine with four-byte words and pointers. Running in
`.obj/demo` keeps intermediate files and interpreter logs together.

For a [Pascal unit](doc/PASCAL-DIALECT.md#declarations--type-system),
compile the unit with `-c` and link its object with the program that
uses it. Keep the unit source alongside the program so ACK can read
the interface. An implementation can inherit its parameters from the
interface, as in [LocUnit](tests/pascal-extensions/locunit.pas). Imported
units share the program's explicit `input` and `output` files.
If you try to link a unit alone, the EM linker reports
unresolved symbols on stderr. An optimized unit may report a missing
`_m_a_i_n` instead of missing standard files.

For browser and Node applications, see the [Wasm compiler and worker API](doc/WASM.md)
and the [Pascal console example](doc/WASM.md#classical-pascal-on-the-em44-console).
The stock Windows installation omits the native `em_int` runner.

## What can I target?

Select a platform with `ack -mTARGET`. The table lists representative
targets on `main`. Availability varies by compiler package and language.

| Architecture or machine | Driver targets and output |
| --- | --- |
| EM virtual machine | Full interpreter images for `em22`, `em24` and `em44`. Compact images for `emvm` and its optional [direct multiplication profile](doc/EGO-WORD-RECURRENCES.md#keeping-a-direct-multiply-on-emvm) `emvm-mul` |
| Intel 8080 / Z80 | `cpm` COM, `z80bench` 8080-compatible binary, `z80native` Z80 binary |
| x86 | `msdos86` DOS COM, `pc86` PC/XT boot image and `linux386` ELF. [`win32` PE32 console programs](HISTORY.md#2026-12-12--windows-console-programs) passed 13 native Windows tests |
| 6502 / 65C02 | `eater65c02` ROM for the Ben Eater-style board and bw-board emulator |
| Motorola 68k | `linux68000` and `linux68k` ELF; `minix68k` for MINIX |
| Motorola 6800 | `e6800` test image for the external `emu6800` emulator (MC6800 backend in development; no file I/O or floating point) |
| 32-bit ARM and Thumb | `linuxarm` ELF, `mps2an385` for QEMU Cortex-M, `rp2040` UF2 for Pico-class boards, `stm32f4`/`stm32f2`/`stm32f1` raw flash images for QEMU Cortex-M, `microbit1` for QEMU micro:bit |
| 8051 / STC | `mcs51`, `stc12`, `stc15`, `stc15w`, `stc89`; Intel HEX, with emulator qualification |
| Other classic ports | `linuxmips`, `linuxppc`, `qemuppc`, `osx386`, `osxppc`, `pdpv7`, and `rpi` (original Pi VideoCore IV, not its ARM CPU) |

**In development:** [Apple Silicon (`osxarm64`)](https://github.com/CrispStrobe/ack/pull/265)
builds and runs a small native console program on the draft branch using Apple's
tools. It is not on `main` and does not yet have a general libc. The MC6800
backend and `e6800` target run C programs without file I/O or floating point on
the external `emu6800` emulator; they are test targets, not a complete system.
AVR backend code
is in-tree, but that does not make Arduino Uno/Nano supported board targets.
See the [platform roadmap](PLAN.md) for micro:bit v2, further STM32 variants and boards, AVR boards, RISC-V and
ESP8266, and the [runner guide](doc/WORKFLOWS.md#choose-a-target-and-runner) for
execution options.

On `main`, full EM22/24/44 now execute exact eight-byte
[signed multiplication](https://github.com/CrispStrobe/ack/pull/344) and
[signed left shift](https://github.com/CrispStrobe/ack/pull/346), including checked
overflow and masked recovery. Their full Linux builds, native long32/long64
checks and pinned Wasm/browser workflows passed before integration.
[Signed conversion](doc/EM64-SIGNED-CONVERSIONS.md) is also merged: `CII`
sign-extends and checks narrowing, including byte and halfword sources, while
the optimizers preserve conversion traps and residual stack bytes. Its combined
full Linux build and native long32/long64 checks pass.
[Signed division](doc/EM64-SIGNED-DIVISION.md) adds `DVI 8` with truncation
toward zero, checked overflow, SIM recovery and returning trap handlers.
[Signed remainder](doc/EM64-SIGNED-REMAINDER.md) adds `RMI 8` with the
same checked, masked and returning-handler behavior.
[Unsigned-to-signed](doc/EM64-UNSIGNED-TO-SIGNED-CONVERSIONS.md) and
[signed-to-unsigned](doc/EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md) conversions
now cover whole-word values through eight bytes.
[Integer-to-floating conversions](doc/EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md)
round once to nearest with ties to even;
[floating-width conversions](doc/EM-FLOAT-CONVERSIONS.md) define rounding,
signed-zero and NaN behavior; and
[floating-to-integer conversions](doc/EM-FLOAT-INTEGER-CONVERSIONS.md)
truncate before signed range checks, with defined masked and unchecked
recovery. The required native, installed-SDK and public Node/browser gates
passed for each increment. Public execution covers EM22/44 and explicitly
refuses EM24. These operations do not enable C `long long` by default on
the EM targets; formatted I/O and exact serialization retain their own tasks.

The last complete SDK rehearsal at `31da8062` qualified Linux x86-64,
both Mac architectures, Windows and Wasm, with verified archived files and
[original receipts](HISTORY.md#2026-12-13--corrected-rc1-rehearsal-qualified).
It predates the PE32 converter correction and the five later conversion
increments described above. Current SDK candidate `891e676b` includes those changes
and the [updated release notes](doc/RELEASE-NOTES-0.1.0-rc.1.md); its complete
package rehearsal must pass before version-tag publication.
The current rehearsal is blocked by two GitHub macOS arm64 runner-acquisition
failures. Source CI, fresh Linux/Node runtime checks and the other platform
jobs passed; both staged sets explicitly omit arm64. The
[qualification handoff](doc/audit/2026-12-14/release-publication-891e676b.md)
retains the successful evidence and exact remaining gates.
See [R-1](PLAN.md#executable-tasks) for the current candidate and qualification.

## What this fork adds

- **Backends and boards:** revived 6502/65C02 and Z80 paths, extended 68k and ARM
  coverage, and added Thumb/Pico and Windows x86 console targets. Expanded the
  [8051/STC language runtimes](doc/I51-LANGUAGES.md) and added `i51asm` plus
  binary, Intel HEX and UF2 image writers.
- **Languages:** extended [Pascal](doc/PASCAL-DIALECT.md) and
  [BASIC](doc/BASIC-DIALECT.md), qualified ISO Pascal against the PVS suite,
  and integrated Algol 68 frontends.
- **EM and interoperability:** expanded exact 64-bit integer execution in EM.
  The separate [EM44W](doc/WIDE-MODEL-DECISION.md) effort widens addresses for
  native 64-bit targets. Added [WebAssembly builds](doc/WASM.md) for browser
  and Node embedders such as Brickwright, and an [external EM path](doc/EXTERNAL-EM.md)
  for other compilers.
- **Testing and distribution:** added target runners, regression suites,
  emulator checks and release tooling. The [cross-host comparison](doc/HOST-REPRODUCIBILITY.md)
  checks C, Pascal and Modula-2 on EM44 and CP/M at `-O0` and `-O1`.
  The [EGO library checks](doc/HOST-WIDTHS.md#ego-compact-libraries) cover
  archive bounds and metadata plus optimized programs in all four main languages.
  The [five-host reader audit](doc/audit/2026-12-13/ego-five-hosts.json) verifies
  84 cases each on Linux, wasm32, both macOS architectures and Windows.
  The native compiler checks also cover EGO at `-O2` through `-O4`.
  The Windows job covers EM44 only, with shared target files. The
  [native comparison results](HISTORY.md#2026-12-12--native-compiler-comparisons)
  include both Apple Silicon and Intel Macs. The [replay checker](doc/HOST-REPRODUCIBILITY.md)
  independently verifies the Linux reference and each consumer's saved
  results, including the paired reference receipt. The [completed four-native-host
  receipt set](doc/audit/2026-12-13/hp7-four-consumers.json) covers 1,698 file
  comparisons and 441 image executions at checkout `01ed30f4`.
  The classic BIN, HEX
  and UF2 writers, together with the 6502 ROM writer, have
  [114 matching checks on all five host profiles](doc/audit/2026-12-13/a65lod-five-hosts.json).
  See the [changelog](CHANGELOG.md) and [current plan](PLAN.md) for
  results and remaining gaps.

## Choose a runner and check the build

For Linux/i386 output, install QEMU user-mode emulation and run the same
C program with the native SDK.

```sh
mkdir -p .obj/demo
(
    cd .obj/demo
    "$ACKDIR/bin/ack" -mlinux386 -ansi -o hello ../../examples/brickwright/smoke.c
    qemu-i386 ./hello
)
```

Expect `ACK smoke ok`. For other machines, use the
[runner guide](doc/WORKFLOWS.md#choose-a-target-and-runner).

| Question | Where to look |
| --- | --- |
| How does ACK encode a target word or pointer? | [Target data models](doc/TARGET-DATA-MODELS.md) |
| Do different compiler hosts write the same object fields? | [Host widths and reproduction commands](doc/HOST-WIDTHS.md) |
| How can I compare compact VM speed and code size? | [Whole-program timings, dispatch counts and image sizes](doc/EGO-WORD-RECURRENCES.md#comparing-whole-programs-on-the-compact-vm) |
| Which loop optimizations preserve overflow checks? | [Full EM and compact EMVM arithmetic](doc/EGO-WORD-RECURRENCES.md) |
| How do I check the compiler itself? | [Warnings and static analysis](doc/HOST-DIAGNOSTICS.md) and [portability plan](doc/HOST-PORTABILITY-PLAN.md) |

See the [documentation guide](doc/README.md) for manuals, platform limits
and test suites. The [SDK guide](doc/WORKFLOWS.md#runtime-and-sdk-ownership)
explains how optional CrispLib providers fit into an ACK program.

## History and license

ACK originated at the Vrije Universiteit Amsterdam and was the MINIX 1 and 2
toolchain. This fork builds on the [original project](https://tack.sourceforge.net/about.html)
and [David Given's continuation](https://github.com/davidgiven/ack). See the
[historical README](README) and [Copyright](Copyright) for the original
project notes, BSD-style terms and component notices.
