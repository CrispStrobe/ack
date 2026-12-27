# Build, compile and run with ACK

Choose one starting point. With an [extracted SDK](#use-an-extracted-sdk)
you can compile immediately. For a source checkout, install the host tools on
[Linux](#build-on-linux) or [macOS](#build-on-macos) and run the
[quick build](#build-and-test-em22-and-em44). For JavaScript applications,
go directly to [browser use](#browser-use).

## Use an extracted SDK

Choose the archive for the computer running the compiler from the
[releases page](https://github.com/CrispStrobe/ack/releases). Check its
digest against the release's `SHA256SUMS` before extracting it. The
[release guide](RELEASING.md) covers archive contents and verification.

For the Apple Silicon `v0.1.0-rc.3` and Intel macOS `v0.1.0-rc.9`
downloads, choose a directory without spaces anywhere in its absolute
path. Those drivers split library arguments at spaces in `ACKDIR`, so
`em_ass` can fail to open the startup file even when it exists. Move the
whole SDK and reset `ACKDIR` if you encounter this error.

The [driver fix on main](audit/2026-12-27/ackdir-paths.json) preserves
spaces in EM22 and EM44 include and library paths. Continue quoting
`"$ACKDIR/bin/ack"` in the shell.

From the extracted directory containing `bin/ack`, run these checks for
the native EM44 example on Linux or macOS.

```sh
export ACKDIR="$PWD"
test -x "$ACKDIR/bin/ack"
test -f "$ACKDIR/share/ack/descr/em44"
test -x "$ACKDIR/lib/ack/em_int"
```

If all three checks succeed, change to a writable working directory and
follow [Run your first program](../README.md#run-your-first-program).
Keep `ACKDIR` absolute so the driver finds the same tools after you change
directories. Check `share/doc/ack/SOURCE.txt` for the matching source.

## Build on Linux

On Debian or Ubuntu, install the following host dependencies. Use a
recent Python 3 and GNU Make 4 or later.

```sh
sudo apt-get update
sudo apt-get install build-essential ninja-build flex bison m4 lua5.3 lua-posix \
    libconfig-dev pkg-config python3 python3-pip
```

The Linux cross-target example below also uses `qemu-user`. The two EM
targets in the quick build run in ACK's own interpreter.

## Build on macOS

Use the Xcode command line tools and Homebrew. Install GNU Make and
the host tools, then put the Homebrew versions of Bison and Flex on
the search path for this shell.

```sh
brew install make ninja bison flex lua coreutils libconfig pkg-config python
export PATH="$(brew --prefix bison)/bin:$(brew --prefix flex)/bin:$PATH"
```

Use `gmake` for the `make` commands below. Building the compiler on Apple
Silicon and [generating a native Apple Silicon program](../tests/wide-model/w5/README.md)
are separate workflows.

## Build and test EM22 and EM44

Start in the source root. The optional Python schema checker uses
`libconf`. The following installs the same version as CI into the local
build directory.

```sh
python3 -m pip install --target .obj/python-deps libconf==2.0.1
export PYTHONPATH="$PWD/.obj/python-deps${PYTHONPATH:+:$PYTHONPATH}"
make NINJA="ninja -j2" check-quick
export ACKDIR="$PWD/.obj/staging"
```

`check-quick` selects EM22 and EM44 by default. It builds the tools for
C, Pascal and Modula-2 examples and runs the quick suite. The two-job
limit applies to Ninja. To compile and run the included C smoke test
separately, use the staged driver and interpreter.

```sh
mkdir -p .obj/demo
(
    cd .obj/demo
    "$ACKDIR/bin/ack" -mem44 -O1 -ansi -o smoke.out ../../examples/brickwright/smoke.c
    "$ACKDIR/lib/ack/em_int" smoke.out
)
```

Expect `ACK smoke ok`. If you change SDKs or build directories, reset
`ACKDIR` before your next compile. A stale value can mix the driver from
one build with libraries from another.

## Build a cross-compiler

Select platforms with `PLATS`. The build includes any EM models needed
to bootstrap those platforms. For example, on Linux with `qemu-user`
installed, use a separate build directory for Linux/i386.

```sh
(
    unset ACKDIR
    make OBJ=.obj/i386 PLATS=linux386 NINJA="ninja -j2" +compiler
    export ACKDIR="$PWD/.obj/i386/staging"
    "$ACKDIR/bin/ack" -mlinux386 -ansi -o .obj/i386/hello examples/brickwright/smoke.c
    qemu-i386 .obj/i386/hello
)
```

This also prints `ACK smoke ok`. To inspect an SDK's installed targets,
list `"$ACKDIR/share/ack/descr"`. The shared `fe` file describes the
frontends. Consult the [target guide](TARGET-SUPPORT.md) before choosing
an execution environment.

## Inspect and execute EM

On a POSIX build with the full EM platforms, compile the same source to a
readable intermediate and a linked EM44 program.

```sh
"$ACKDIR/bin/ack" -mem44 -c.e examples/brickwright/smoke.c -o .obj/smoke.e
"$ACKDIR/bin/ack" -mem44 examples/brickwright/smoke.c -o .obj/smoke.out
"$ACKDIR/lib/ack/em_int" .obj/smoke.out
```

The interpreter executes `smoke.out`. Use `smoke.e` to inspect the EM
instructions or as input for further compiler stages. EM44 uses four-byte words and pointers.
See [the interpreter manual](../util/int/int.1) for diagnostics, trace/stop
options and resource settings.

The same interpreter can run linked Pascal and Modula-2 images. From the
checkout root with `ACKDIR` set, this prints `126` twice.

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
program that imports it, and link both objects. The [Pascal unit rules](PASCAL-DIALECT.md#declarations--type-system)
describe interfaces and the program's shared standard files.

To call C from Pascal and return through a Pascal function, try the
[separate compilation example](../tests/pascal-c/README.md). It shows
how to pass a fixed array, select startup code and propagate errors
across the language boundary.

## Troubleshoot a first run

| Symptom | Check |
| --- | --- |
| The driver cannot find a tool or platform description | Run `echo "$ACKDIR"` and `ls "$ACKDIR/share/ack/descr"`. Check that the selected target is installed and use the driver in the same SDK. |
| The EM interpreter is missing | Check for `lib/ack/em_int`. A POSIX source build can add it with `make +em-interpreter` using the same `OBJ` and `PLATS` as the original build. |
| The operating system rejects a generated executable | Check the selected target. Use `em_int` for linked EM images and the appropriate OS or emulator for machine code. |
| A build picked unexpected targets | Check exported `PLATS` and `ACK_PLATS`. The latter overrides the platform list. Use a separate `OBJ` directory to isolate a different configuration. |

## Choose a test suite

From the checkout root, list the local checks or run the quick suite
against an existing staging directory.

```sh
python3 scripts/ack-test.py --list
python3 scripts/ack-test.py --staging "$ACKDIR" --suite quick
```

The ARM suite needs a `linuxarm` compiler and the corresponding QEMU
tools. The [C runtime suite](../scripts/check-c-runtime.sh) uses several
platforms including Linux i386 and m68k, MS-DOS and CP/M. Check the
suite's prerequisites before running it on a restricted SDK. See the
[contributing guide](../CONTRIBUTING.md) for additional test commands.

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
