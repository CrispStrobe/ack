# Target qualification kit (PLAN P3 T-S1)

A small deterministic program set that every ACK target runs, with expected
output, a runner table, and a JSON receipt per platform. A target counts as
qualified for this kit when its receipt says every applicable program compiled,
produced the exact expected output, and recorded artifact sizes, CPU time and
the stack-depth probe.

The kit is deliberately boring and identical everywhere: no timers, no
randomness, no file I/O, no locale. Anything platform specific is expressed
either in the expected output (line endings are normalised, see below) or in
`runners.json`.

## Layout

    tests/targets/
      README.md                this file
      runners.json             one compile template and one run template per platform
      run.py                   driver: compile, run, compare, write receipts
      programs/
        c/                     arrays, divmod, fib, hello42, hello48, recurse,
                               stackprobe, structs, switch, widths
        pascal/                the same nine programs, plus probes/
        pascal/probes/         the 35 Pascal feature probes from
                               pascal-basic-corpus (original fixtures)
        modula2/               the same nine programs
        basic/                 hello42, hello48, fib, arrays, switch, widths
    each program is NAME.ext with NAME.expect beside it, and NAME.stdin when
    it reads input.

`run.py --list` prints the platforms and programs the table discovers.

## Running

    python3 tests/targets/run.py --staging .obj/nat/staging --platform em44 --platform cpm

Receipts land in `.obj/targets/<platform>.json` (one file per platform) and the
work directory `.obj/targets/<platform>/work/` keeps every source copy,
artifact and compiler diagnostic. Useful options:

    --program hello42      one program (by stem) instead of all of them
    --opt 1                compile with -O1 instead of unoptimized
    --emulator qemu-i386   host emulator for linux386 (needs qemu-user)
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

Everything else is compared byte exactly, including the spaces ACK BASIC puts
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

Adding a platform is one entry: pick the driver flag as `model`, list the
languages its libraries and front ends support, give the artifact suffix and
format, and put the execute command in `run`. Nothing in `run.py` changes.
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
| em22, em44 | `ack -mem22/44` | `lib/ack/em_int` (built by `make`) | EM header | yes |
| cpm | `ack -mcpm` | `plat/cpm/emu/+emu/emu` (`make plat/cpm/emu/+emu`) | load image | yes |
| pc86 | `ack -mpc86` | `plat/pc86/emu/+emu/emu` (`make plat/pc86/emu/+emu`) | boot floppy | yes |
| linux386 | `ack -mlinux386` | the ELF runs natively on an x86_64 Linux host, or under `qemu-i386` | ELF `PT_LOAD` | yes, one program |
| msdos86 | `ack -mmsdos86` | DOSBox-X through `scripts/dos_execution.py` (INT 21h launcher, `--dosbox`) | load image | no (local/VPS) |
| eater65c02 | not merged yet | see below | | |

eater65c02 (PR #193) is not on `origin/main` at the time of writing, so the
hook is documented here instead of wired: the platform will build a 32 KiB ROM
(`ack -meater65c02`), and its runner is `plat/eater65c02/tools/run-rom.mjs`
under `node`, needing `BW_BOARD_DIR` to point at a bw-board checkout. As a
runner table entry that is:

    "eater65c02": {
      "model": "eater65c02",
      "languages": ["c", "pascal", "modula2", "basic"],
      "compile": ["{ack}", "-m{model}", "{opt}", "-o", "{artifact}", "{source}"],
      "run": ["node", "{staging}/../plat/eater65c02/tools/run-rom.mjs", "{artifact}"],
      "requires": ["{staging}/bin/ack", "{obj}/plat/eater65c02/tools/run-rom.mjs"],
      "artifacts": {"suffix": ".rom", "format": "rom"},
      "console": {"line_endings": ["\r\n"], "strip_trailing_blank": true}
    }

`artifacts.format: "rom"` will need a size rule (image bytes are ROM; RAM comes
from the platform's memory map), and `run-rom.mjs` must be given the board
directory in its environment. Neither can be done from this branch because the
platform itself does not exist here.

## Local commands

macOS arm64 (this worktree):

    mkdir -p .obj/nat/tmp
    sed 's/^PLATS = all$/PLATS = em22 em44 cpm linux386 pc86 msdos86/' Makefile > .obj/nat/Makefile
    TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=<pip --target libconf dir> \
      gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
      NINJA='ninja -j3' AB_SANDBOX=no +compiler +em-interpreter
    TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=<same> \
      gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
      NINJA='ninja -j3' AB_SANDBOX=no plat/cpm/emu/+emu plat/pc86/emu/+emu
    python3 tests/targets/run.py --staging .obj/nat/staging \
      --platform em22 --platform em44 --platform cpm --platform pc86

x86_64 Linux host or VPS (build once, then run everything except DOS):

    gmake -j2      # same PLATS line, LUA=lua5.3
    gmake plat/cpm/emu/+emu plat/pc86/emu/+emu
    python3 tests/targets/run.py --staging .obj/lin/staging \
      --platform linux386 --platform em44 --platform cpm --platform pc86

DOS (needs a DOSBox-X binary; no emulator is packaged with ACK):

    python3 tests/targets/run.py --staging .obj/lin/staging --platform msdos86 \
      --dosbox /path/to/dosbox-x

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
