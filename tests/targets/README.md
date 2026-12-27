# Target qualification kit

Build and run the [common fixtures](programs/) with an installed ACK SDK.
The [runner table](runners.json) selects the compiler target, supported
languages, execution command and console rules. Each JSON report identifies
the programs that ran, the programs that failed and any skipped cases.
A filtered run covers only the selected programs.

## Layout

    tests/targets/
      README.md                this file
      runners.json             one compile template and one run template per platform
      run.py                   driver: compile, run, compare, write receipts
      check-eater65c02.py     compare repeated C builds and VIA execution
      programs/
        c/                     arrays, divmod, fib, hello42, hello48, recurse,
                               stackprobe, structs, switch, widths
        pascal/                nine programs, plus probes/
        pascal/probes/         the 35 Pascal feature probes from
                               pascal-basic-corpus (original fixtures)
        modula2/               nine programs
        basic/                 hello42, hello48, fib, arrays, switch, widths
    each program is NAME.ext with NAME.expect beside it, and NAME.stdin when
    it reads input.

`python3 tests/targets/run.py --staging "$ACKDIR" --list` prints the
platforms and programs the table discovers.

## Running

From the checkout root, set `ACKDIR` to the [SDK directory](../../doc/WORKFLOWS.md)
and choose an installed platform.

    python3 tests/targets/run.py --staging "$ACKDIR" --platform em44 --program c/hello42

Receipts land in `.obj/targets/<platform>.json` (one file per platform) and the
work directory `.obj/targets/<platform>/work/` keeps compiler artifacts.
The report includes diagnostics and hashes of the original source files.

### Common options

    --program hello42      one program (by stem) instead of all of them
    --opt 1                compile with -O1 instead of unoptimized
    --emulator qemu-i386   host emulator for linux386 (needs qemu-user)
    --bw-board DIR         cw-board source for eater65c02 (or set BW_BOARD)
    --dosbox /path/dosbox-x DOS execution for msdos86
    --output DIR           another receipt directory

Explicitly requested platforms must run at least one applicable case.
A missing runner, unknown program or empty selection fails the check. With
no platform filter, unavailable platforms are reported as skipped and at
least one platform must pass. Platforms declaring `exit_status` require
exit code zero. DOS must also pass its launcher checks. A console with
`read_until` must produce the marker before the deadline, even when the
program has already printed the expected output.

## The receipt

Each receipt records the toolchain (paths, SHA-256, git revision, dirty flag),
the runner command and the console rules, then one row per program:

* `compile`: argv, exit code, stdout/stderr bytes.
* `artifact`: bytes, SHA-256, and sizes the output format carries. For EM load
  files the footer of the EM header gives the text segment (ROM), and data plus
  BSS (RAM); for the pc86 floppy the image is the ROM; for ELF32 the sum of
  `PT_LOAD` file sizes; for a `.COM` the load image.
* `run`: argv, exit code, timeout flag, CPU seconds (RUSAGE_CHILDREN delta),
  wall seconds, and the exact stdout bytes.
* `match`: expected text and the normalised actual text.
* `measurements`: `romBytes`, `ramBytes`, `loadBytes`, `cpuSeconds`,
  `wallSeconds`, and for the C `stackprobe` the `stackProbe` measurement
  (`depth`, `spanBytes`, `strideBytes`).

Programs that a platform's languages do not cover are reported as `skipped`
with the reason, and programs whose refusal is expected are reported as
`refused` with the reason. Both are visible in the receipt, never silent.

## Stack-depth probe

`programs/c/stackprobe.c` recurses 16 levels, records the address of a local in
every frame, and prints `stack ok` on stdout plus one measurement line

    depth 16 span 516 stride 34

The `depth`/`span`/`stride` numbers differ per platform (they are the calling
convention's frame size and the stack actually touched); the runner removes
that line before the exact-output comparison and stores the numbers in
`measurements.stackProbe`. A platform without that measurement failed the
probe, which is visible as `{"error": "probe printed no measurement"}`.

## Console normalisation

The expected files are platform independent: LF line endings, no trailing
blank padding. `runners.json` declares how each platform's console differs:

* `line_endings` maps the platform's newline (`\r\n` for CP/M and DOS, `\n\r`
  for the pc86 BIOS) to `\n`.
* `strip_trailing_blank` removes the blank padding a CP/M 128-byte console
  record leaves after the last line.
* `read_until` stops a runner that never exits (the pc86 boot image ends in a
  loop after printing `Halted.`).
* `strip` removes framing the guest cannot avoid (the pc86 banner and halt
  marker).

The Eater console requires the final LF and preserves trailing bytes.
Other consoles accept a missing final LF. Pascal feature probes compare
whitespace-separated tokens. The common fixtures check the spaces ACK BASIC puts
around numbers and the field widths the Pascal and Modula-2 sources pass
explicitly.

## The runner table

`runners.json` has one entry per platform:

    "em44": {
      "model": "em44",
      "languages": ["c", "pascal", "modula2"],
      "compile": ["{ack}", "-m{model}", "{opt}", "-o", "{artifact}", "{source}"],
      "run": ["{staging}/lib/ack/em_int", "{artifact}"],
      "requires": ["{staging}/bin/ack", "{staging}/lib/ack/em_int"],
      "artifacts": {"suffix": ".out", "format": "em"},
      "console": {"line_endings": ["\r\n"], "strip_trailing_blank": true}
    }

Placeholders: `{ack}`, `{model}`, `{opt}` (the flag set for `--opt`),
`{source}`, `{artifact}`, `{work}`, `{staging}`, `{obj}` (the build root, i.e.
the parent of the staging directory) and `{emulator}` (the `--emulator`
prefix). An argument that expands to the empty string is dropped, which is how
`{emulator}` disappears when a target runs natively.

For a command-based runner, set `model` to the driver target, list the
languages covered by the kit, give the artifact suffix and format, and
put the execute command in `run`. The Eater command also uses `{root}`
for the ACK checkout, `{board}` for cw-board and `{node}` for the Node
executable. Files in `runner_sources` are required and hashed.
`requires` makes a platform skip cleanly (with a reason in the receipt) when
its runner has not been built.

`capabilities` lists per language the programs that language genuinely cannot
express (`structs` and the C-only `stackprobe` for ACK BASIC); those rows are
`skipped` with the stated reason rather than quietly missing. A platform can
also declare `restrictions`: a program the platform provably cannot run yet,
with the exact failure in the reason (em22's `file of` probe traps with
"Addressing non existent memory"). A restriction is a documented gap, not a
pass, and `NOTES-KIT.md` at the repository root carries the evidence.

## Platforms and where they run

| platform | compile | execute | sizes | CI |
| --- | --- | --- | --- | --- |
| em22, em44 | `ack -mem22/44` | `lib/ack/em_int` (built by `make`) | EM header | em44 smoke only |
| cpm | `ack -mcpm` | `plat/cpm/emu/+emu/emu` (`make plat/cpm/emu/+emu`) | load image | yes |
| pc86 | `ack -mpc86` | `plat/pc86/emu/+emu/emu` (`make plat/pc86/emu/+emu`) | boot floppy | yes |
| linux386 | `ack -mlinux386` | the ELF runs natively on an x86_64 Linux host, or under `qemu-i386` | ELF `PT_LOAD` | yes, one program |
| msdos86 | `ack -mmsdos86` | DOSBox-X through `scripts/dos_execution.py` (INT 21h launcher, `--dosbox`) | load image | no (local/VPS) |
| eater65c02 | `ack -meater65c02` | Node and the cw-board GPASCAL machine | ROM and observed RAM writes | local |

## Eater 65C02

Use an SDK containing `eater65c02` and `bin/a65lod`, Node on PATH and
a [cw-board checkout](https://github.com/CrispStrobe/cw-board/tree/5d479028886f67c7c046ef72abac71b9966be921)
containing `src/m6502-machine.js`. The linked revision is the one used
for the [original runs](../../doc/audit/2026-12-27/eater65c02.json).
Those runs predate the [C startup correction](../../plat/eater65c02/tests/README.md#test-the-runtime).
Use a rebuilt SDK. The current measurement mode rejects writes outside
RAM and the VIA, including those from older C startup objects.

```sh
export BW_BOARD=/path/to/cw-board
python3 tests/targets/check-eater65c02.py --staging "$ACKDIR"
```

This [smoke test](check-eater65c02.py) builds `c/hello42` and
`c/hello48` twice in separate directories. Repeated builds must agree
on the ROM hash, raw serial output, cycle count, heap end, stack spans
and RAM usage. The edit must change the ROM and print `48` in
place of `42`. Use `--bw-board DIR` to override the environment.
For all ten C fixtures, including recursion and the stack probe, run

```sh
for opt in 0 1; do
    python3 tests/targets/check-eater65c02.py --staging "$ACKDIR" \
        --full --opt "$opt" --output ".obj/eater-$opt" || exit 1
done
```

The [ROM runner](../../plat/eater65c02/tools/run-rom.mjs) starts at
the reset vector and decodes the VIA serial line at 4800 baud. In
`--metrics` mode it steps one instruction at a time until EOT (0x04)
or 20 seconds of simulated time at 1 MHz. The smoke test also sets a
15-second host timeout per execution. A successful runner exit means
EOT arrived. The ROM exposes no process exit code.

| Measurement | Meaning |
| --- | --- |
| `romBytes` | Complete 32 KiB ROM including padding and vectors |
| `ramBytes` | Distinct RAM addresses written, including startup, zero page and both stacks |
| `cycles` | Machine cycles through the instruction that completes EOT reception |
| `heapEnd` | Final heap break from the little-endian pointer at `$0069` |
| `hardwareStackBytes` | Span from `$0200` down to the lowest address written in page one |
| `softwareStackBytes` | Span from `$3FF0` down to the lowest write at or above the heap break |

The stack measurements depend on the [ACK startup and heap layout](../../plat/eater65c02/libsys/head.s).
They measure the range of writes during one run. Unused space inside
a measured span still counts toward its size.
The two stack spans can peak at different times. Cycle counts describe
the emulator only. The [platform suite](../../plat/eater65c02/tests/run-tests.sh)
also covers Pascal, BASIC and cleanup after `main` returns.

## Local commands

See the [build instructions](../../doc/WORKFLOWS.md) for host dependencies.
For a source build with the EM interpreter and the CP/M and pc86 emulators,
use GNU Make (`gmake` on macOS) and keep the same platform list across builds.

    make PLATS="em22 em44 cpm pc86" +compiler +em-interpreter plat/cpm/emu/+emu plat/pc86/emu/+emu
    python3 tests/targets/run.py --staging .obj/staging --platform em22 --platform em44 --platform cpm --platform pc86

For a DOS SDK, pass a DOSBox-X executable explicitly.

    python3 tests/targets/run.py --staging "$ACKDIR" --platform msdos86 --dosbox /path/to/dosbox-x

## Language notes the kit records

* Pascal `mod` in ACK's `em_pc` yields a non-negative remainder for a positive
  divisor (`-7 mod 3` is 2, while `-7 div 3` is -2); the language's arithmetic
  is checked by `scripts/test-pascal-division.py`.
* Modula-2 `DIV`/`MOD` floor (`-7 DIV 3` is -3, `-7 MOD 3` is 2), so the same
  program prints different numbers in Pascal and Modula-2; the C program uses
  truncating division and the sign of the dividend.
* ACK BASIC has no records and no recursive procedures, prints a space before
  positive numbers and after every number, and needs integer variables (`A%`)
  on targets without floating point such as CP/M.
* ISO 7185 requires a positive divisor for `mod`, so the Pascal program tests
  the sign combinations that the language allows and the C program tests all
  four.
* ACK's default Pascal dialect accepts `Inc`/`Exit`, case-`else`,
  `$hex` constants, case ranges, and underscores. PR #213 added Turbo Pascal
  strings, so probe `31_tp_string` now compares its output alongside probes
  32–35. Use `-s` for strict ISO 7185.


## CI

`.github/workflows/ccpp.yml` runs one program (`hello42`) on every platform
that job already builds, so the kit stays cheap: em44, cpm and pc86 in the
Linux job and linux386 under `qemu-i386`. The full matrix, other optimization
levels, DOS and any emulator that needs extra dependencies stay local commands.
