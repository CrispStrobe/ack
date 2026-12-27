# NOTES-KIT.md — target qualification kit (PLAN P3 T-S1)

Factual log: what was built, the exact commands, the real output, and the
problems found. Branch `feat/target-qualification-kit` in
`/Users/christianstrobele/code/local/ack-targetkit`. The branch was rebased onto
`origin/main`, now `b774954b8` (merge of PR #190, "Accept common Turbo Pascal
and ISO 10206 extensions in em_pc"); the first pass was built on 1c6334940.
Nothing was pushed.

## Builds

macOS arm64, this worktree (background job, ~9 minutes wall, `ninja -j3`):

    mkdir -p .obj/nat/tmp
    sed 's/^PLATS = all$/PLATS = em22 em44 cpm linux386 pc86 msdos86/' Makefile > .obj/nat/Makefile
    TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
      gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
      NINJA='ninja -j3' AB_SANDBOX=no +compiler +em-interpreter

Last lines: `[6561/6561] EXPORT util/int/+all/.obj/nat/staging/lib/ack/em_int`,
`ninja: no work to do.`, `EXIT=0`. After the rebase onto b774954b8 the same
command rebuilt the changed front end, its libraries and everything downstream
(`.obj/nat/build2.log`: `[4667/4667]`, `ninja: no work to do.`, `EXIT=0`).

The two emulators are separate targets (a few seconds):

    TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=... gmake -f .obj/nat/Makefile OBJ=.obj/nat \
      PREFIX=$PWD/.obj/nat/staging LUA=lua NINJA='ninja -j3' AB_SANDBOX=no \
      plat/cpm/emu/+emu plat/pc86/emu/+emu
    # .obj/nat/plat/cpm/emu/+emu/emu (77568 bytes)
    # .obj/nat/plat/pc86/emu/+emu/emu (234592 bytes)

x86_64 Linux host (`ssh vps`, Ubuntu 24.04, 4 cores, ~2.5 GB available): the
worktree was sent with `tar --exclude=.obj --exclude=.git` (later the kit tree
was overlaid on a `git clone` of a `git bundle` of the same commit, because
`scripts/dos_execution.py` reads `git log -1`). Build:

    python3 -m pip install --target .obj/python-deps libconf==2.0.1
    mkdir -p .obj/lin/tmp
    sed 's/^PLATS = all$/PLATS = em22 em44 cpm linux386 pc86 msdos86/' Makefile > .obj/lin/Makefile
    TMPDIR=$HOME/ack-targetkit-tests/repo/.obj/lin/tmp \
      PYTHONPATH=$HOME/ack-targetkit-tests/repo/.obj/python-deps \
      gmake -j2 -f .obj/lin/Makefile OBJ=.obj/lin PREFIX=.../.obj/lin/staging \
      LUA=lua5.3 NINJA='ninja -j2' AB_SANDBOX=no +compiler +em-interpreter
    # EXIT=0

No system package was installed on the Mac. On the VPS, DOSBox-X 2025.02.01
plus its shared libraries were obtained *without* a system install:
`scripts/fetch-dos-test-deps.py --output ~/ack-targetkit-tests/dos-deps`
(downloads and `dpkg-deb -x` extracts the pinned emulator) and
`apt-get download` + `dpkg-deb -x` of libinstpatch-1.0-2, libfluidsynth3,
libsdl2-2.0-0, libjack-jackd2-0, libpipewire-0.3-0, libpulse0, libasound2t64,
libsndfile1, libogg0, libopus0, libdbus-1-3, libglib2.0-0t64, libgl1,
libxkbfile1, libxrandr2, libx11-6, libfreetype6, libreadline8t64, libgomp1,
libssl3t64 into `~/ack-targetkit-tests/dos-libs/root`. `apt-get download` does
not install anything; the wrapper `~/ack-targetkit-tests/bin/dosbox-x` sets
`LD_LIBRARY_PATH` to those private directories and execs the real binary. That
wrapper is what `--dosbox` points at (the runner records its SHA-256 and the
`LD_LIBRARY_PATH` in the receipt).

## Runs (real summary output)

macOS, `.obj/nat/staging`, after the rebase onto b774954b8:

    python3 tests/targets/run.py --staging .obj/nat/staging \
      --platform em22 --platform em44 --platform cpm
    platform   status   passed failed skipped refused timeout
    em22       passed       61      0       7       1       0
    em44       passed       62      0       6       1       0
    cpm        passed       16      0      53       0       0

Before the rebase (base 1c6334940) the same three platforms gave
em22 57/0/7/5, em44 58/0/6/5, cpm 16/0/53: the four Turbo/ISO 10206 probes
32-35 now compile and pass, so `refused` drops from five to one. The pc86 run
of the first pass was 10 passed / 0 failed and is unchanged by the rebase
(no C route changed); it was not repeated here because the request covered
em22, em44 and cpm.

VPS, `.obj/lin/staging`, measured on the pre-rebase base (1c6334940); PR #190
only changes the Pascal front end, so the only difference on that host today is
em44's four extra Pascal passes (58 -> 62 passed, 5 -> 1 refused). linux386,
cpm, pc86 and msdos86 build C/BASIC only and are unaffected:

    python3 tests/targets/run.py --staging .obj/lin/staging \
      --platform linux386 --platform em44 --platform cpm --platform pc86 \
      --platform msdos86 --dosbox ~/ack-targetkit-tests/bin/dosbox-x
    platform   status   passed failed skipped refused timeout
    linux386   passed       10      0      59       0       0
    em44       passed       58      0       6       5       0
    cpm        passed       16      0      53       0       0
    pc86       passed       10      0      59       0       0
    msdos86    passed       16      0      53       0       0

`refused` = `31_tp_string`, the only probe `em_pc` still refuses (the Turbo
string type). Probes 32-35 (`Inc`/`Exit`, case-`else`, `$hex` constants, case
ranges) pass since PR #190. `skipped` = programs whose language this platform does not have (CP/M
and pc86 have no Pascal/Modula-2 route, BASIC is CP/M and DOS only) plus the
listed restrictions below.

The exact CI commands (also run on the VPS, exit codes 0):

    python3 tests/targets/run.py --staging .obj/lin/staging --program hello42 \
      --platform em44 --platform cpm --platform pc86          # em44 3, cpm 2, pc86 1 passed
    python3 tests/targets/run.py --staging .obj/lin/staging --program hello42 \
      --platform linux386 --emulator qemu-i386                # 1 passed

## Receipt measurements (real values)

`tests/targets/run.py` writes `.obj/targets/<platform>.json`. Sizes and the
stack probe for `hello42` and `stackprobe`:

    platform  hello42 load/rom/ram            stackprobe span/stride (16 frames)
    em22      rom 7646  ram 3150              span 290  stride 19
    em44      rom 7312  ram 3465              span 516  stride 34
    cpm       load 7931                       span 130  stride 8
    pc86      rom 13688                       span 130  stride 8
    linux386  load 14384                      span 260  stride 17
    msdos86   load 14194                      span 130  stride 8

EM sizes come from the load-file header (`textBytes` = ROM, `dataBytes + bssBytes`
= RAM); pc86's ROM is the floppy image; linux386's `loadBytes` is the sum of the
`PT_LOAD` file sizes; a `.COM` records the load image. CPU time is the
`RUSAGE_CHILDREN` delta, so it is the guest's own CPU time, not wall clock
(DOS includes DOSBox-X startup: ~0.23 s CPU / 0.53 s wall per program).

## Findings while writing the fixtures

* **Turbo/ISO 10206 extensions are accepted by default since PR #190.** The four
  probes `32_tp_inc_exit`, `33_tp_case_else`, `34_tp_hex_const` and
  `35_tp_case_range` compile unchanged and print the expected output on em22
  and em44; only the Turbo string type (`31_tp_string`) is still refused, and
  `runners.json` now lists that one alone. Their expectations needed no edit:
  probe 32/34 print integers without a width, which the probes' token
  comparison already tolerates. Strict ISO is still available as `-s`.
* **Pascal `mod` is a non-negative remainder.** `-7 div 3` is -2 but `-7 mod 3`
  is 2 on em_pc, so `i - (i div j) * j` does not hold for negative `i`;
  `lang/pc/comp/cstoper.c` cites `0 <= r < j` and `scripts/test-pascal-division.py`
  uses the same (Python `%`) oracle. Modula-2 floors instead: `-7 DIV 3` = -3,
  `-7 MOD 3` = 2, and C truncates with the remainder taking the dividend's sign.
  The three programs intentionally print different numbers.
* **ISO 7185 requires a positive divisor for `mod`.** `7 mod -3` is a compile
  error ("only positive j in 'i mod j'"), so the Pascal fixture covers the four
  sign combinations that the language allows, the C fixture all four.
* **Pascal's default writeln width is 11.** `writeln(42)` prints ten spaces and
  `42`; every kit program that wants plain output passes `:1` explicitly. The
  corpus probes carry no widths, so their expected output is compared token by
  token (whitespace collapsed), exactly as `pascal-basic-corpus` does.
* **ACK BASIC prints a space before a positive number and after every number**
  (`PRINT 42` is `_42_`), needs `A%`-style integer variables on CP/M (floating
  point traps: the first version printed `TRAP!`), and has no records or
  recursive procedures, which `runners.json` records as capabilities rather
  than silently omitting the programs.
* **CP/M console output is padded to the 128-byte BDOS record** (`42\r\n` plus
  123 blanks); the runner strips trailing blank padding only, never inner
  spaces. CP/M also has no exit status, so exact output is the whole oracle.
* **CP/M's default stack is small.** A recursive `total(100)` produced no output
  at all (silent trap); depth 10/20/40/60/80 printed 55/210/820/1830/3240, depth
  100 printed nothing. The recursion fixture uses depth 60, which every
  platform runs.
* **em22 cannot run the `file of` probe.** `30_file_of.pas` traps on em22 with
  `trap "Addressing non existent memory" ... line 3` after `Pointer arithmetic
  yields pointer to bad segment`; em44 passes it. It is listed under
  `restrictions` for em22 with that exact reason.
* **pc86 never exits.** The boot image prints `ACKBOOT` / `Running.` and ends in
  a loop after `Halted.`, so the runner reads to the marker, kills the
  emulator, and strips banner and halt framing (declared in `runners.json`).
* **Windows-style CRLF is not universal.** CP/M and DOS emit `\r\n`, the pc86
  BIOS emits `\n\r`; both are normalised from the runner table.

## Gaps at the original checkpoint

For the current Eater 65C02 runner, see the [C matrix](tests/targets/README.md#eater-65c02).


* **eater65c02 (PR #193) is not merged.** `git merge-base --is-ancestor
  4202e516f origin/main` fails; the PR head is `eee741885` on
  `feat/mos6500-platform`. `runners.json` carries the entry as a hook that skips
  with that reason; wiring it needs the platform, `artifacts.format: "rom"` size
  rules and `BW_BOARD_DIR=/Users/christianstrobele/code/local/bw-board-master`
  in the runner's environment.
* **No qemu-user on macOS.** `linux386` receipts come from an x86_64 Linux host
  (native static i386, or `--emulator qemu-i386`); the Mac can only *compile*
  those ELFs (verified: a Mac-built ELF prints `42` both natively and under
  `qemu-i386` on the VPS).
* **DOS stays out of CI.** It needs DOSBox-X plus shared libraries that CI does
  not install today; the CI step therefore covers em44, cpm, pc86 and linux386
  with one program each, and DOS remains a local/VPS command.
* **`msdos86` input is not wired.** The INT 21h launcher in
  `scripts/dos_execution.py` has no stdin channel, so the two probes that read
  input are only exercised on em22/em44 (they are the only platforms with an
  input-reading Pascal route anyway).
