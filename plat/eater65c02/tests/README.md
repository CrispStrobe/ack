# Eater 65C02 ROM checks

Use an [ACK SDK](../../../doc/WORKFLOWS.md) with the current
`eater65c02` startup object and system library. Set `ACKDIR` to the
absolute path of the SDK and `BW_BOARD` to a
[cw-board checkout](https://github.com/CrispStrobe/cw-board/tree/5d479028886f67c7c046ef72abac71b9966be921).
The commands below run from the ACK checkout with Node on PATH.

## Test the runtime

```sh
sh plat/eater65c02/tests/run-tests.sh "$ACKDIR"
```

The [cleanup program](cleanup.c) registers an exit handler and returns
from `main`. It must print `cleanup ok` before sending EOT. In older C
ROMs the startup code passed the argument size to
[`Asp`](../../../mach/6500/libem/asp.s) with the bytes reversed. It
added `$0600` to the software stack pointer where it needed `$0006`.
On the next push the CPU wrote to `$45E8`, above the end of RAM at
`$3FFF`. A program could finish printing before the bad write.

Relink C and BASIC programs with the corrected
[entry code](../../../lang/cem/libcc.ansi/head_65.s). BASIC also needs
the new [signal routine](../libsys/signal.c) in `libsys.a`. BASIC
requests handlers at startup. The board has no signal delivery, so
`signal()` returns `SIG_ERR` and sets `errno` to `EINVAL`. The BASIC
checks cover integer PRINT and END. They make no assumptions about
floating point, file I/O or error recovery.

## Compare two CPU cores

Install `py65==1.2.0` in a Python environment for this optional check.
For example, with `uv` installed, run

```sh
uv run --no-project --with py65==1.2.0 python plat/eater65c02/tests/compare-cores.py \
    --staging "$ACKDIR" --bw-board "$BW_BOARD"
```

The [comparison](compare-cores.py) builds the common 42 and 48 programs
in C, Pascal and BASIC, plus the cleanup and signal tests. Each image
runs first with 16 KiB of RAM filled with `$A5`, then after a CPU reset
with RAM retained. Both boots start through the reset vector. The
runner stops on the first serial EOT and rejects writes outside RAM and
the modeled output device. A separate one-millisecond run must stop
before EOT.

cw-board uses the GPASCAL machine. The Py65 adapter implements the RAM
and ROM ranges and the VIA direction and output registers needed for
PA1 transmission. It samples eight data bits at 4800 baud. The test
compares serial bytes including EOT, the SHA-256 digest of all RAM,
distinct addresses written, heap end and both stack spans. It checks
repeatability of cycle counts within each core and records the two
counts separately. Counts start after reset and end at EOT. See the
[measurement definitions](../../../tests/targets/README.md#eater-65c02).
These checks cover emulated execution. There is no guest exit status.

The default report is `.obj/eater-cores.json`. Add either of the
following options to extend the run.

* `--crisplib /path/to/CrispLib` loads the original Pascal CRC-16 test
  and two includes with `git show` from
  [CrispLib c01a533d](https://github.com/CrispStrobe/CrispLib/tree/c01a533da25b42ab70c35d2cbcabfff32e487dd2).
  It selects `CRISP_PASCAL_ONLY` and requires `CRC16 OK` followed by LF
  and EOT. Allow time for about 52 million simulated cycles per boot.
* `--brickwright /path/to/brickwright` checks the [offline Code supplier](code-supplier.mjs).
  It uses the checkout's package verifier, compiles the four C and
  Pascal sources, checks the ROM slot and machine preset, and compares
  each delivered image with the tested native bytes. The Pascal entry
  filename must match the editor's `main.pas` because it appears in the
  ROM. This is a Node test of the compiler and media handoff.

## Reproduce the historical package failure

The [recorded run](../../../doc/audit/2026-12-27/eater-cores.json)
used Brickwright `c2aee9c399` with its packaged ACK rc.9. Its Pascal
images matched. Its C images contained the reversed operands. With that
checkout only, add `--expect-old-startup` alongside `--brickwright`.
This requires exactly the two changed operand bytes and a rejected
write to `$45E8` on both cores. Omit the option when qualifying an
updated package.

## Check the Wasm release archive

The [release test](../../../tests/wasm/eater65c02.mjs) shares the
[Py65 adapter](py65_eater.py) with the two-core replay. It compiles
the C exit handler and Pascal 48 at `-O0` and `-O1` from the extracted
package. Each boot has a one-second simulated budget. The adapter
rejects malformed images, unsupported writes, missing EOT and reset
differences. The test checks the exact serial bytes. To include native
ROM comparisons, pass the matching SDK as the fourth argument, as
the release job does.

```sh
node tests/wasm/brickwright-package.mjs "$PACKAGE" "$ACK_REVISION" "$EMU8051_RUN" "$ACKDIR"
```

This command also runs the other package checks and needs the
[workflow's 8051 runner](../../../.github/workflows/brickwright-wasm-release.yml).
It rejects packages marked with a test-only runtime override.

## Test a Code package in Chromium

Use a native SDK from the same compiler revision as the Wasm package.
Different optimizers can produce different ROM bytes even when the
programs print the same text. Set `BW` to a Brickwright checkout with
its Node dependencies installed. Playwright uses the existing Chromium
installation. Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` to select a
shared executable.

To check an extracted package before installing it, set `PACKAGE` to the
directory containing `manifest.json` and `ACK_REVISION` to the expected
full ACK commit from the release. In the Python environment with Py65,
run

```sh
python3 plat/eater65c02/tests/compare-cores.py \
    --staging "$ACKDIR" --bw-board "$BW_BOARD" --brickwright "$BW" \
    --package "$PACKAGE" --revision "$ACK_REVISION" --chromium \
    --output .obj/eater-code.json
```

Omit both `--package` and `--revision` to check the installed compiler.
Unset `BW_ACK_WASM_PACKAGE` and `BW_ACK_WASM_REVISION` for either run.
Use Brickwright's release checks to verify the archive and build receipt
before changing the supplier pin.

The [browser test](code-chromium.mjs) serves Code modules, compiler
files and cw-board on loopback. It blocks external requests and runs
the compiler worker on both edits in C and Pascal plus the C exit
handler. Node and Chromium must deliver the native ROM bytes to the
`rom` slot of `ack-eater65c02`. Each browser cold boot must also match
the cw-board serial stream through EOT, final RAM digest and cycle
count. The test exercises the unbundled modules and machine handoff.
It does not drive the editor UI or test a physical board.

The [published compiler](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-dca0891d101e7bb0589fc38d6d3f12b7b28d75c5)
at `dca0891d1` includes the startup correction. See the [release and
installation results](../../../doc/audit/2026-12-27/eater-release.json)
for the native builds, the browser replay and the installed package in
[CrispWright #3053](https://github.com/CrispStrobe/crispwright/pull/3053).

### Replay the rc.9 experiment

The [December report](../../../doc/audit/2026-12-27/eater-code.json)
records a test-only package. The compiler stays at rc.9 and only the
Eater C startup object changes. To recreate it, use Brickwright
`c2aee9c399` and extract the [rc.9 macOS x86-64 SDK](https://github.com/CrispStrobe/ack/releases/tag/v0.1.0-rc.9)
into a **disposable directory**. Point `ACKDIR` at its absolute `ack`
path and export it. The following commands modify that copy of the SDK.
The added signal routine supports the native BASIC checks.

```sh
set -e
export ACKDIR
mkdir -p .obj
(
    src=$PWD
    cd .obj
    system="$ACKDIR/share/ack/eater65c02"
    "$ACKDIR/bin/ack" -meater65c02 -c -o "$system/c-ansi.o" "$src/lang/cem/libcc.ansi/head_65.s"
    "$ACKDIR/bin/ack" -meater65c02 -O1 -c "$src/plat/eater65c02/libsys/signal.c"
    "$ACKDIR/bin/aal" r "$system/libsys.a" signal.o
)
PACKAGE="$PWD/.obj/eater-rc9-test"
ACK_REVISION=16aa505c991035bd2c8b93430f09334e480988ba
python3 doc/audit/2026-12-27/eater-fixture.py "$BW" "$ACKDIR" "$PACKAGE"
```

The [fixture helper](../../../doc/audit/2026-12-27/eater-fixture.py)
requires a new output directory and checks input and output hashes
against the report. Run the Chromium command above with these values.
Keep the fixture local. Its manifest records `testOnlyRuntimeOverride`
and it has no release build receipt.
