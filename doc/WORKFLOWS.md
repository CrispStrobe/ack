# Build, compile and run with ACK

Choose one starting point. With an [extracted SDK](#use-an-extracted-sdk)
you can compile immediately. For a source checkout, install the host tools on
[Linux](#build-on-linux) or [macOS](#build-on-macos) and run the
[quick build](#build-and-test-em22-and-em44). For JavaScript applications,
go directly to [browser use](#browser-use).

## Use an extracted SDK

Download the archive for your host operating system from the
[releases page](https://github.com/CrispStrobe/ack/releases) and verify its
checksum against the release's `SHA256SUMS` before extracting (see
[RELEASING.md](RELEASING.md) for verification commands).

Set `ACKDIR` to the absolute path of the extracted directory containing
`bin/ack`, and keep `"$ACKDIR/bin/ack"` quoted in shell commands. (If you are
using an older macOS `rc.3` or `rc.9` archive, extract it into a path without
spaces.)

Verify that the driver, target descriptor, and EM interpreter are in place:

```sh
export ACKDIR="$PWD"
test -x "$ACKDIR/bin/ack"
test -f "$ACKDIR/share/ack/descr/em44"
test -x "$ACKDIR/lib/ack/em_int"
```

If all three checks succeed, change to a writable working directory and
follow [Run your first program](../README.md#run-your-first-program).
Keep `ACKDIR` absolute so the driver finds the same tools after you change
directories. Check `share/doc/ack/SOURCE.txt` for the matching source commit.

## Build on Linux

On Debian or Ubuntu, install the following host dependencies. Use Python 3
and GNU Make 4 or later.

```sh
sudo apt-get update
sudo apt-get install build-essential ninja-build flex bison m4 lua5.3 lua-posix \
    libconfig-dev pkg-config python3 python3-pip
```

Install `qemu-user` (for example `qemu-i386`, `qemu-arm`, `qemu-m68k`) to run
cross-compiled Linux binaries, or `qemu-system-arm` to run Cortex-M firmware.
The EM targets (`em22`, `em24`, `em44`) run in ACK's built-in `em_int`
interpreter with no external emulator required.

## Build on macOS

Use the Xcode command line tools and Homebrew. Install GNU Make and
the host tools, then put the Homebrew versions of Bison and Flex on
the search path for this shell.

```sh
brew install make ninja bison flex lua coreutils libconfig pkg-config python
export PATH="$(brew --prefix bison)/bin:$(brew --prefix flex)/bin:$PATH"
```

Use `gmake` in place of `make` for the commands below. Building the host
compiler on Apple Silicon and
[generating a native Apple Silicon program](../tests/wide-model/w5/README.md)
are separate workflows.

## Build and test EM22 and EM44

From the repository root, install `libconf` (used by the build schema checker)
and run `check-quick`:

```sh
python3 -m pip install --target .obj/python-deps libconf==2.0.1
export PYTHONPATH="$PWD/.obj/python-deps${PYTHONPATH:+:$PYTHONPATH}"
make NINJA="ninja -j2" check-quick
export ACKDIR="$PWD/.obj/staging"
```

`check-quick` builds the EM22 and EM44 compilers, runtime libraries, and
`em_int`, then runs the quick verification suite. Adjust `-j2` to match your
CPU cores. To compile and run the included C smoke test separately:

```sh
mkdir -p .obj/demo
(
    cd .obj/demo
    "$ACKDIR/bin/ack" -mem44 -O1 -ansi -o smoke.out ../../examples/brickwright/smoke.c
    "$ACKDIR/lib/ack/em_int" smoke.out
)
```

Expect `ACK smoke ok`. Whenever you switch SDKs or `OBJ` directories, update
`ACKDIR` so the driver does not mix tools from one build with libraries from
another.

## Build a cross-compiler

Select one or more platforms with `PLATS` (without editing `Makefile`). The
build automatically includes any EM models needed to bootstrap the selected
platforms. For example, to build and test a Linux/i386 cross-compiler in an
isolated `OBJ` directory:

```sh
(
    unset ACKDIR
    make OBJ=.obj/i386 PLATS=linux386 NINJA="ninja -j2" +compiler
    export ACKDIR="$PWD/.obj/i386/staging"
    "$ACKDIR/bin/ack" -mlinux386 -ansi -o .obj/i386/hello examples/brickwright/smoke.c
    qemu-i386 .obj/i386/hello
)
```

This prints `ACK smoke ok`. List `"$ACKDIR/share/ack/descr"` to see every
target installed in your staging tree or SDK. Consult
[TARGET-SUPPORT.md](TARGET-SUPPORT.md) for per-target runtime and emulator
notes.

## Multi-file compilation and static libraries

Compile individual translation units with `-c`, package reusable modules into
a static archive with `aal`, and link them together:

```sh
# 1. Compile each source file to an object (.o on native targets, .m/.k on EM)
"$ACKDIR/bin/ack" -mlinux386 -O1 -c math_util.c
"$ACKDIR/bin/ack" -mlinux386 -O1 -c main.c

# 2. Create a deterministic static library archive with a symbol index
"$ACKDIR/bin/aal" crD libmath_util.a math_util.o

# 3. Inspect symbols and section sizes
"$ACKDIR/bin/anm" libmath_util.a
"$ACKDIR/bin/asize" main.o math_util.o

# 4. Link the program against the archive
"$ACKDIR/bin/ack" -mlinux386 -o app main.o libmath_util.a
```

Use `-L<dir>` and `-l<name>` when linking installed libraries, or pass archive
paths directly on the command line. See [TOOLS.md](TOOLS.md) for all `aal`,
`em_led`, and `anm`/`ashow`/`asize`/`astrip` options.

## Inspect and execute EM

Use `-c.<suffix>` to stop the driver at any intermediate representation, and
`-v` to print the exact commands executed at each stage:

```sh
# Preprocessed C
"$ACKDIR/bin/ack" -mem44 -c.i examples/brickwright/smoke.c -o .obj/smoke.i

# Human-readable EM assembly
"$ACKDIR/bin/ack" -mem44 -c.e examples/brickwright/smoke.c -o .obj/smoke.e

# Linked EM44 load image, disassembly, and execution
"$ACKDIR/bin/ack" -mem44 examples/brickwright/smoke.c -o .obj/smoke.out
"$ACKDIR/lib/ack/em_int" -d .obj/smoke.out | head -n 30
"$ACKDIR/lib/ack/em_int" .obj/smoke.out
```

Use `-R<phase><arg>` to pass flags directly to an internal phase (for example
`-Rcem-wa` for extra C front-end warnings, or `-Rasld-p` to print the EM
procedure table). See [TOOLS.md](TOOLS.md#pipeline-phase-names) for all phase
names.

The same `em_int` interpreter runs linked Pascal and Modula-2 images. From the
checkout root with `ACKDIR` set, both commands below print `126`:

```sh
mkdir -p .obj/demo
(
    cd .obj/demo
    "$ACKDIR/bin/ack" -mem44 -O1 ../../tests/ego/mul.p -o pascal.out
    "$ACKDIR/lib/ack/em_int" pascal.out
    "$ACKDIR/bin/ack" -mem44 -O1 ../../tests/ego/mul.mod -o modula.out
    "$ACKDIR/lib/ack/em_int" modula.out
)
```

For a Pascal unit, compile with `-c`, keep its source accessible to the
program that imports it, and link both objects. The
[Pascal dialect guide](PASCAL-DIALECT.md#declarations--type-system) describes
interfaces and shared standard files.

To call C from Pascal and return through a Pascal function, see the
[separate compilation example](../tests/pascal-c/README.md). It demonstrates
passing fixed arrays, selecting startup code (`-.p` / `-.c`), and propagating
errors across the language boundary.

## Develop with sanitizers and strict warnings

When modifying compiler front ends, optimizers, assemblers, linkers, or the EM
interpreter, build and test in isolated `OBJ` directories with AddressSanitizer,
UndefinedBehaviorSanitizer, and `-Werror` enabled:

```sh
# Build and run targeted component tests under GCC ASan + UBSan + -Werror
ASAN_OPTIONS=detect_leaks=0 make OBJ=.obj/san ACK_SANITIZE=1 ACK_WERROR=1 \
    util/ack/+test util/ass/+test util/int/+test \
    lang/cem/cpp.ansi/+test lang/cem/cemcom.ansi/+test

# Verify clean compilation and tests under Clang with -Werror
make CC=clang OBJ=.obj/clang ACK_WERROR=1 \
    util/ack/+test util/ass/+test util/int/+test

# Run the full compiler sanitizer suite
make check-sanitize
```

Keep sanitizer builds in a separate `OBJ` directory (such as `.obj/san`) so
they do not overwrite your normal staging tree under `.obj/staging`.

## Troubleshoot a first run

| Symptom | Check |
| --- | --- |
| The driver cannot find a tool or platform description | Run `echo "$ACKDIR"` and `ls "$ACKDIR/share/ack/descr"`. Check that the selected target is installed and use the driver in the same SDK. |
| The EM interpreter is missing | Check for `lib/ack/em_int`. A POSIX source build can add it with `make +em-interpreter` using the same `OBJ` and `PLATS` as the original build. |
| The operating system rejects a generated executable | Check the selected target. Use `em_int` for linked EM images and the appropriate OS or emulator for machine code. |
| A build picked unexpected targets | Check exported `PLATS` and `ACK_PLATS`. The latter overrides the platform list. Use a separate `OBJ` directory to isolate a different configuration. |
| Unclear which phase failed or which flags were passed | Re-run the `ack` command with `-v` (or `-v2`) to print every phase invocation and argument list. |

## Choose a test suite

From the checkout root, list available test suites or run one or more suites
against an existing staging directory:

```sh
python3 scripts/ack-test.py --list
python3 scripts/ack-test.py --staging "$ACKDIR" --suite controls --suite quick
```

See [TOOLS.md](TOOLS.md#scriptsack-testpy) for the full suite table and
[CONTRIBUTING.md](../CONTRIBUTING.md) for pull-request verification guidelines.
The ARM suite needs a `linuxarm` compiler and `qemu-arm`; the
[C runtime suite](../scripts/check-c-runtime.sh) exercises Linux i386/m68k,
MS-DOS, and CP/M targets.

## Choose a target and runner

| Goal | Driver target | Output and execution |
| --- | --- | --- |
| Test C on a Linux host | `linux386` or `linux68k` | Linux ELF, with the corresponding QEMU user-mode runner when needed |
| Develop for CP/M-80 | `cpm` | COM program for a CP/M guest |
| Develop for 16-bit DOS | `msdos86` | COM program for a DOS guest |
| Develop for protected-mode DOS | `msdos386` | EXE for a 32-bit DPMI host. [Check x87 support](WASM-DOS386-LOADER-QUALIFICATION.md#floating-point-execution) before running floating-point code. |
| Test a MINIX 68k console program | `minix68k` | [Bounded application runner](audit/2026-12-26/minix68k/README.md) with a software floating-point profile for Algol 68S |
| Build for an IBM PC-compatible machine | `pc86` | Bootable PC/XT floppy image |
| Build a Windows x86 console program | `win32` | [Native Windows console suite](../HISTORY.md#2026-12-12--windows-console-programs) with 13 PE32 executables and recorded EM44 results |
| Develop for a Ben Eater-style 65C02 machine | `eater65c02` | [Measure a ROM on cw-board](../tests/targets/README.md#eater-65c02), [compare resets with Py65](../plat/eater65c02/tests/README.md#compare-two-cpu-cores) or [test a compiler package in Chromium](../plat/eater65c02/tests/README.md#test-a-code-package-in-chromium) |
| Try a Z80-specific binary | `z80native` | Z80 bench binary; `z80bench` is the separate 8080-compatible path |
| Develop for RP2040 | `rp2040` | UF2; use the Pico runner, or copy the image to a board in BOOTSEL mode |
| Run Thumb code in QEMU | `mps2an385` | Cortex-M evaluation-board binary |
| Run STM32F4 code in QEMU | `stm32f4` | Cortex-M4 raw flash image (`-M netduinoplus2`), semihosting console |
| Run STM32F1 code in QEMU | `stm32f1` | Cortex-M3 raw flash image (`-M stm32vldiscovery`), semihosting console |
| Run STM32F2 code in QEMU | `stm32f2` | Cortex-M3 raw flash image (`-M netduino2`), semihosting console |
| Run micro:bit v1 code in QEMU | `microbit1` | Cortex-M0 raw flash image (`-M microbit`), semihosting console |
| Develop for an Arduino Uno or Nano | `atmega328p` | Intel HEX for the ATmega328P; experimental, [bounded runtime](../plat/atmega328p/README.md) |
| Develop for an 8051 board | `mcs51` or part-specific STC platform | Intel HEX firmware for an 8051 machine or emulator |
| Inspect or run EM | `em22`, `em24`, or `em44` | Readable `.e` with `-c.e`, or a linked image for the EM interpreter |

Use `ack -mTARGET` to select a native driver target. The target sets the runtime, calling conventions and output format. Consult the [target inventory](../wasm/targets.json) for the browser driver and the [external EM guide](EXTERNAL-EM.md) for EM model width and foreign-frontend inputs.

The [target matrix](../scripts/target-matrix.py) and [qualification kit](../tests/targets/runners.json)
record which runners are automated. A descriptor on `main`, an emulator pass,
and a tested hardware or release package are different levels of support.
The `rpi` descriptor targets VideoCore IV; use `linuxarm` for the separate
32-bit ARM Linux target. The Apple Silicon console preview is opt-in on `main`. Build
`gmake OBJ=.obj/osxarm64 +osxarm64` on macOS with Apple developer tools.
The [console test guide](../tests/wide-model/w5/README.md) explains how to
run the installed driver probes without adding the preview to a release SDK.
The [target and emulator guide](TARGET-SUPPORT.md) lists runtime and model
limits.

The EM linker records interpreter options in the linked image. For example,
`ack -mem44 --t -o program.out program.e` clears the TEST bit, while `-+t`
enables the checked interpreter behavior. The default is enabled. Repeated
options apply in command-line order. `em22`, `em24`, `em44` and `emvm` write
these flags into the image. The selected runner determines which flags it
honors. Pascal's `--d` still enables the frontend's `long` type.

### Compare Cortex-M firmware in QEMU and LabWired

Build the `microbit1`, `stm32f1`, and `stm32f4` targets. Run the
[LabWired comparison](../tests/cortex-m/run-labwired.mjs) with Node,
`qemu-system-arm`, a cw-board checkout with its dependencies installed,
and a verified LabWired Node.js artifact. The artifact and the cw-board
debug target must support firmware exit status.

```sh
BW_BOARD=/path/to/cw-board LABWIRED_WASM=/path/to/artifact/nodejs \
  node tests/cortex-m/run-labwired.mjs .obj/staging
```

The runner compiles one image per board and compares the same image in
both emulators. It checks exact semihosting output, exit status, stopped
stepping and reset with the LabWired JIT disabled and enabled. It uses
the full 256 KiB nRF51822 flash map for micro:bit v1. Exit 77 means the
optional engine or board path was not supplied. An explicitly supplied
incompatible artifact fails the test.

### Compare STM32F4 firmware in QEMU and Renode

Build `plat/stm32f4/+all` and install `qemu-system-arm`. Use the
[Renode 1.17.1 portable release](https://github.com/renode/renode/releases/tag/v1.17.1).
On Apple Silicon, mount the arm64 DMG and use the executable under
`Renode.app/Contents/MacOS/renode`. On a Linux VPS, extract the portable
archive for the host architecture and pass its `renode` executable.

```sh
python3 tests/cortex-m/run-renode.py --staging .obj/staging --renode /path/to/renode
```

The runner uses a private monitor configuration with the network monitor
disabled. On first use, Renode's STM32F4 model may fetch its SVD metadata.
It checks exact console output and guest status 42 on both engines.
Missing default tools or SDK files produce exit 77. An explicitly
selected Renode executable that cannot be found produces a failure.

### Compare a Pico UF2 in rp2040js and LabWired

From the checkout, build the `rp2040` platform. To compare both engines,
use a cw-board checkout and a LabWired CLI that supports its RP2040 chip
profile. Install the rp2040js version used by the target matrix.

```sh
npm install --prefix .obj/tools/npm --ignore-scripts --no-audit --no-fund rp2040js@1.4.3
BW_BOARD=/path/to/cw-board LABWIRED=/path/to/labwired \
  node plat/rp2040/tools/rp2040-run.mjs --uf2 blink.uf2 --engine both
```

Use a fixture with ACK's UART exit marker for the comparison. Check that
both engines appear in the report, since a missing engine can be skipped. The
[rp2040 test suite](../tests/rp2040/run-tests.py) exercises exact output
and status. The [runner guide](TARGET-SUPPORT.md#labwired) describes the
two boot paths and model limits.

### Flash an STC part

ACK produces Intel HEX. Use a separate board flasher, for example
[stcgal](https://github.com/grigorig/stcgal):

```sh
ack -mstc12 -O -o blink.ihx blink.c
stcgal -P stc12 -p /dev/ttyUSB0 blink.ihx
```

Use `-P stc15` or `-P stc89` for those parts and follow the flasher's
power-cycle prompt. See [i51asm](I51-ASM.md) for assembly inputs.

### Runtime and SDK ownership

ACK owns the C runtime it needs to link ordinary programs: startup, standard
headers and libc, and the platform-specific ABI and OS bridges. Keep portable
libc implementations in `lang/cem/libcc.ansi` and platform glue under `plat/`.
[CrispLib](https://github.com/CrispStrobe/CrispLib) is a separate, optional
cross-language SDK for application libraries. It can target ACK and exercise
ACK's ABI, but is not required to build ACK or link standard C programs.

## Browser use

The Wasm package hosts ACK's real driver and compiler stages. Its JavaScript
API accepts multiple source files, selects a target/language and returns bytes,
diagnostics and a filename. Dedicated workers enforce request/output limits,
deadlines and cancellation. The editor supports target selection, artifact
downloads and verified offline installation.

Extract a qualified package into your application's static assets and serve it
over HTTP(S). This example compiles and executes a Pascal CP/M program with
separate compiler and execution workers:

```js
import { createCompiler } from "./ack-wasm/ack.mjs";
import { createCpmRunner } from "./ack-wasm/cpm.mjs";

const compiler = createCompiler();
const runner = createCpmRunner({ timeoutMs: 30000 });
try {
  const compiled = await compiler.compile({
    target: "cpm",
    language: "pascal",
    files: { "main.p": "program hello(output); begin writeln('Hello') end.\n" },
  });
  const result = await runner.run({ artifact: compiled.artifact });
  console.log(result.exitCode, new TextDecoder().decode(result.stdout));
} finally {
  compiler.dispose();
  runner.dispose();
}
```

The runner preserves binary console bytes and uses fresh ephemeral files and
memory for each run. Its exit status and output remain available for your own
acceptance checks. Selecting another compiler target returns that target's
artifact; it does not switch the CP/M worker into a different machine.

For linked EM programs, see the [Wasm compile-and-run example](WASM.md#run-an-external-em-program). The [Wasm guide](WASM.md) documents capability queries, compiler and runner limits, the pinned SDK and offline installation.
