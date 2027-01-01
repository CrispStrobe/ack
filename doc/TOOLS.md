# ACK Tools, CLI, and Build Reference

This reference documents the command-line tools, driver flags, environment
variables, build options, and test suites in the Amsterdam Compiler Kit (ACK).
For hands-on walkthroughs, see [WORKFLOWS.md](WORKFLOWS.md). For how the
stages fit together internally, see [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Environment variables

| Variable | Used by | Purpose |
| --- | --- | --- |
| `ACKDIR` | `ack` | Absolute path to the installed or staged ACK root directory containing `bin/ack`, `lib/ack/`, and `share/ack/`. |
| `ACKM` | `ack` | Default target machine name when `-m<target>` is omitted (for example `em44` or `linux386`). |
| `ACKFE` | `ack` | Override the path to the front-end description file (default: `$ACKDIR/share/ack/descr/fe`). |
| `ACK_TEMP_DIR` / `TMPDIR` | Build & tools | Directory for temporary intermediate files created during compilation and builds. |
| `PLATS` / `ACK_PLATS` | `make` | Space-separated list of target platforms to build (for example `PLATS="em44 linux386"`). `ACK_PLATS` takes precedence over `PLATS`. |
| `OBJ` | `make` | Build output directory (default: `.obj`). Use separate `OBJ` directories to isolate sanitizer, Clang, or platform builds. |

---

## `ack` — Compiler Driver

`ack` orchestrates preprocessing, language compilation, EM optimization,
machine-code generation, assembly, linking, and binary format conversion based
on the front-end descriptor (`share/ack/descr/fe`) and the selected platform
descriptor (`share/ack/descr/<target>`).

```sh
ack -m<target> [options] input... [-l<lib>...] [-o <output>]
```

### Core driver options

| Option | Description |
| --- | --- |
| `-m<target>` | Select the target platform (for example `-mem44`, `-mlinux386`, `-mcpm`, `-mstm32f4`, `-mstc12`). List installed targets with `ls "$ACKDIR/share/ack/descr"`. |
| `-o <file>` | Write the final output file to `<file>` instead of the platform's default output name (`a.out`, `e.out`, `cpm.com`, etc.). |
| `-c` | Compile and assemble inputs to object files (`.o`, or `.m`/`.k` on EM targets) without linking. |
| `-c.<suffix>` | Stop the pipeline after producing files with `.<suffix>` (for example `-c.i` preprocessed C, `-c.e` readable EM, `-c.k` compact EM, `-c.s` target assembly, `-c.o` object file). |
| `-O` / `-O<n>` | Enable optimization. `-O` and `-O1` run the EM peephole optimizer (`em_opt`); `-O2` through `-O6` enable the EM global optimizer (`em_ego`) and post-global peephole pass (`em_opt2`). `-O0` disables optimization. |
| `-x <lang>` | Force the input language for subsequent files regardless of filename extension (`c`, `pascal`/`pas`, `modula2`/`modula-2`/`m2`, `basic`, `fortran`/`f77`, `occam`, `algol68`/`a68`, `em`, `assembler`/`asm`). Pass `-x none` to restore extension-based detection. |
| `-R<phase><arg>` | Pass `<arg>` directly to a specific pipeline phase (for example `-Rcem-g`, `-Rpc-s`, `-Rled-v`, `-Rasld-p`). See [Pipeline phase names](#pipeline-phase-names). |
| `-v` / `-v<n>` | Increase verbosity. `-v` prints each phase command as it runs; `-v2` and higher print transformation and flag-resolution details. |
| `-t` | Keep intermediate temporary files instead of deleting them after compilation. |
| `-k` | Continue processing remaining input files after an error in an earlier file. |
| `-w` | Suppress driver warning messages (also forwarded to front ends that accept `-w`). |
| `-.<suffix>` | Explicitly select the runtime startup system (for example `-.c` or `-.p`) when linking objects from multiple languages. |
| `-r.<suffix>` | Add the runtime libraries for `.<suffix>` to the link line without changing the startup object. |
| `-l<name>` | Link against library `lib<name>.a` from the target library directories. |
| `--version` | Print the ACK driver version and exit. |

### Common language and preprocessor options

These options are mapped by `share/ack/descr/fe` to the appropriate front end:

| Option | Front ends | Description |
| --- | --- | --- |
| `-D<name>[=<val>]` | `cpp` | Define a preprocessor macro. |
| `-U<name>` | `cpp` | Undefine a preprocessor macro. |
| `-I<dir>` | `cpp`, `m2`, `f77` | Add `<dir>` to the header/module include search path. |
| `-P` / `-C` | `cpp` | Omit `#line` directives (`-P`) or retain comments (`-C`) in preprocessed output. |
| `-ansi` | `cem`, `f77` | Enable ANSI C mode (default for `em_cemcom.ansi`) or ANSI C output from `f2c`. |
| `-KR` | `cem` | Enable K&R C compatibility relaxations. |
| `-g` | `cem`, `pc`, `m2` | Emit source debugging metadata. |
| `-L` / `-NL` | `cem`, `pc`, `m2`, `ocm`, `basic` | Control EM line-number (`LIN`/`FIL`) emission. Line updates are suppressed by default (`-L`); pass `-NL` to emit them for interpreter stepping and source-line diagnostics. |
| `-w`, `-wa`, `-wo`, `-ws` | `cem` | Control C front-end warnings (`-w` suppress all, `-wa` ANSI warnings, `-wo` old-style warnings, `-ws` strict warnings). |
| `-V<spec>` | `cem`, `pc`, `m2`, `ocm` | Override type size and alignment descriptors (normally populated automatically from the platform `descr`). |
| `--<flag>` / `-+<flag>` | `pc`, `m2`, `em_ass` | Pass single-letter toggles to Pascal/Modula-2 (for example `--d` enables Pascal `long`, `-Rpc-s` enables strict ISO Pascal) or set/clear `e.out` header flags (`--t`/`-+t` for checked interpreter mode). |
| `-EGO-<opt>` | `ego` | Pass options directly to the EM global optimizer (`em_ego`). |
| `-fregister-arguments` | `ego`, ARM | Enable register-argument calling convention on supported targets. |

### Pipeline suffixes and phase names

#### Standard file suffixes

| Suffix | Contents | Produced by |
| --- | --- | --- |
| `.c`, `.i` | C source / preprocessed C | User / `cpp.ansi` |
| `.p`, `.pas` | Pascal source | User |
| `.mod`, `.def` | Modula-2 implementation / definition module | User |
| `.bas` | ACK BASIC source | User |
| `.f` | Fortran 77 source (translated to `.c` via `f2c`) | User |
| `.ocm` | Occam 1 source | User |
| `.8`, `.a68` | Algol 68S source | User |
| `.e` | Human-readable EM assembly | User / `em_decode` |
| `.k` | Compact binary EM | Front ends / `em_encode` |
| `.m` | Peephole-optimized compact EM | `em_opt` |
| `.gk`, `.g` | Globally optimized compact EM (pre/post `em_opt2`) | `em_ego` / `em_opt2` |
| `.s`, `.so` | Target assembly (pre/post target optimizer `top`) | `ncg` / `mcg` / `cg` / `be` / `top` |
| `.o`, `.a` | `ack.out` object file / `aal` static library archive | `as` / `aal` |
| `e.out` | Linked EM interpreter load image | `em_ass` |

#### Pipeline phase names

Use these names with `-R<phase><option>` to pass flags directly to a stage:

- **Front-end phases** (`share/ack/descr/fe`): `cpp`, `f77`, `cem`, `pc`, `m2`, `ocm`, `basic`, `a68s`, `encode`, `opt`, `ego`, `opt2`, `decode`.
- **Target phases** (`share/ack/descr/<target>`): `be` (code generator), `asopt` (target peephole optimizer `top`), `as` (target assembler), `led` (link editor `em_led`), `cv` (format converter), or `asld` (`em_ass` on EM platforms).

Example: pass `-s` (strict ISO mode) to the Pascal front end and `-v` to the linker:

```sh
"$ACKDIR/bin/ack" -mem44 -Rpc-s -Rasld-p -o hello.out hello.p
```

---

## EM Tools

### `em_encode` and `em_decode`

Convert between human-readable EM (`.e`) and compact binary EM (`.k`). Both
read from a file argument (or `stdin` if omitted) and write to `stdout`.

```sh
"$ACKDIR/lib/ack/em_decode" program.k > program.e
"$ACKDIR/lib/ack/em_encode" program.e > program.k
```

### `em_opt` and `em_opt2`

Compact EM peephole optimizers (`util/opt`). `em_opt` runs before `em_ego`;
`em_opt2` runs after `em_ego` to clean up globally optimized EM.

```sh
"$ACKDIR/lib/ack/em_opt" [-L] [-n] [-m<num>] [input.k] > output.m
```

| Option | Description |
| --- | --- |
| `-L` | Optimize for library archives (preserve external procedure boundaries). |
| `-n` | Disable pattern-based peephole rewrites (perform basic cleanup only). |
| `-m<num>` | Set maximum multiplication shift/add expansion count (`-m0` disables multiplication expansion before `em_ego`). |

### `em_ass` — EM Assembler and Linker

Assembles and links one or more compact EM modules (`.k`/`.m`/`.g`) and EM
archives (`.a`) into a standalone `e.out` load image for `em_int` or `emvm`.

```sh
"$ACKDIR/lib/ack/em_ass" [options] input... [-o e.out]
```

| Option | Description |
| --- | --- |
| `-o <file>` | Write the linked EM load image to `<file>` (default: `e.out`). |
| `-U` | Allow unresolved external references in the output image. |
| `-u` | Do not treat undefined symbols as fatal during archive scans. |
| `-p` | Print a procedure address/offset table (`textbytes`, proc number, name, file) to `stdout`. |
| `-m` | Print a global symbol map. |
| `-d` | Dump internal assembler state and symbol tables (diagnostic mode). |
| `-r` | Include relocation tables in `-d` dumps. |
| `-w` | Suppress warning messages. |
| `-s<size>` | Select internal table size preset: `-ss` (small), `-sm` (medium), `-sl` (large), `-sx` (extra-large). |
| `--wide` | Assemble an EM44W (4-byte word, 8-byte pointer) load image. |
| `-+t` / `--t` | Set (`-+t`, default) or clear (`--t`) the `TEST` header bit for checked interpreter execution. |
| `-+p` / `--p`, `-+f` / `--f`, `-+c` / `--c`, `-+e` / `--e` | Set or clear `PROFILE`, `FLOW`, `COUNT`, and `EXTRA` header flags in the output `e.out`. |

### `em_int` — Full Checked EM Interpreter

Executes linked EM22, EM24, and EM44 `e.out` load images with runtime memory,
alignment, stack, and trap checking.

```sh
"$ACKDIR/lib/ack/em_int" [options] [e.out [guest-args...]]
```

| Option | Description |
| --- | --- |
| `-d` | Disassemble the text segment of the load image to `stdout` and exit without executing. |
| `-n<count>` | Stop execution after `<count>` EM instructions (`0` = unlimited). |
| `-h<bytes>` | Cap guest heap growth to `<bytes>` (triggers `EHEAP` trap when exceeded). |
| `-s<bytes>` | Cap guest stack growth to `<bytes>` (triggers `ESTACK` trap when exceeded). |
| `-r<bytes>` | Override the Function Return Area (FRA) size limit (must be at least `2 * psize`). |
| `-I<trap>` | Pre-set the trap ignore mask bit `<trap>` (`0`–`15`). |
| `-W<num>` | Disable interpreter warning number `<num>`. |
| `-m<file>` | Write interpreter warnings and messages to `<file>` instead of `int.mess`. |
| `-t` | Enable instruction tallying (`int.tally`). |
| `-T<ms>` | Fix the guest UTC wall clock to `<ms>` milliseconds since the Unix epoch. |
| `-E<n>` | Enable source-line stops (`LIN`/`LNI`) after skipping `<n>` line events. |
| `-B<line[:file]>` | Add a source-line breakpoint (optionally scoped to `:file`). |
| `-S<mode>` | Step mode for line stops: `-Si` (step into), `-So<LB>` (step over), `-Su<LB>` (step out). |
| `-V<dist:len>` | Dump `<len>` bytes of frame locals at `LB - dist` when a line stop triggers. |
| `-A<off:len:ext>` | Dump `<len>` bytes of frame arguments at `AB + off` (verified against extent `<ext>`) on a line stop. |
| `--file-limits` | Query (`em_int --file-limits`) or enforce bounded guest file quotas during execution. |
| `--clock-capabilities` | Print fixed-clock support and maximum supported timestamp, then exit. |
| `--wide <image>` / `--wide-shared <image> [args...]` | Run an EM44W (4/8) load image in standalone or shared-argument mode. |
| `L=<mask>` / `LOGFILE=<path>` / `STOP=<inr>` | Configure interpreter execution logging (for example `L=a-z1 LOGFILE=trace.log`). |

---

## Linker, Archiver, and Object Utilities

### `em_led` — Link Editor (`ack.out`)

Links `ack.out` object files (`.o`) and `aal` archives (`.a`) into a combined
`ack.out` executable or relocatable object.

```sh
"$ACKDIR/lib/ack/em_led" [options] input... [-o output]
```

| Option | Description |
| --- | --- |
| `-o <file>` | Output filename (default: `a.out`). |
| `-a<sec>:<align>` | Set alignment (in bytes) for section `<sec>`. |
| `-b<sec>:<base>` | Set base load address for section `<sec>` (decimal or `0x` hex). |
| `-r` | Produce a relocatable output object (retain relocation records). |
| `-s` | Strip the symbol table from the output. |
| `-n` | Produce a pure/shared-text header layout where supported. |
| `-c` | Leave common symbols unresolved in relocatable output. |
| `-u <sym>` | Force `<sym>` to be entered as an undefined symbol to pull its archive member into the link. |
| `-v` | Verbose linking diagnostics. |
| `-k` | Continue after recoverable errors. |
| `-S` / `-O` | Section/output layout flags used by platform descriptors. |

### `aal` — Archive and Library Maintainer

Creates, updates, lists, and extracts ACK static library archives (`.a`) with
an embedded symbol table (`__.SYMDEF`) for fast linking by `em_led` and `em_ass`.

```sh
"$ACKDIR/bin/aal" <key>[modifiers] archive [file...]
```

| Key / Modifier | Description |
| --- | --- |
| `r` | Replace or add member files and rebuild the archive symbol index. |
| `q` | Quickly append files to the end of the archive. |
| `t` | List archive members (`tv` for verbose sizes and timestamps). |
| `x` | Extract named members (or all members if none specified). |
| `d` | Delete named members from the archive. |
| `p` | Print member contents to `stdout`. |
| `c` | Suppress the message when creating a new archive. |
| `u` | With `r`, replace only members newer than those already in the archive. |
| `v` | Verbose output. |
| `D` | Deterministic mode (zero timestamps/UIDs/GIDs for reproducible builds). |
| `s` | Regenerate the archive symbol table. |
| `F` | Read member filenames from a list file. |

Example: create a deterministic static library:

```sh
"$ACKDIR/bin/aal" crD libmyutil.a foo.o bar.o
"$ACKDIR/bin/aal" tv libmyutil.a
```

### Object inspection and format converters (`util/amisc`)

Installed under `$ACKDIR/bin/`:

| Tool | Purpose |
| --- | --- |
| `anm [opts] file...` | List symbols (value, type, section, name) in `ack.out` objects or `aal` archives. |
| `asize file...` | Print section sizes (text, rom, data, bss, total) of `ack.out` objects or archives. |
| `ashow file...` | Dump the full headers, section tables, relocations, and symbol table of an `ack.out` file. |
| `astrip file...` | Remove symbol and relocation tables from an `ack.out` file. |
| `aelflod` | Convert `ack.out` to Linux ELF (`linux386`, `linuxarm`, `linux68k`, `linux68000`, `linuxmips`, `linuxppc`). |
| `apelod` | Convert `ack.out` to Windows PE32 (`win32`). |
| `aslod` / `aslod68` | Convert `ack.out` to flat binary / COM / MINIX / 6800 loader formats (`cpm`, `msdos86`, `e6800`, etc.). |
| `a65lod` | Convert `ack.out` to 6502/W65C02 ROM image (`eater65c02`). |
| `aihexlod` | Convert `ack.out` to Intel HEX (`mcs51`, `stc89`, `stc12`, `stc15`, `stc15w`, `atmega328p`). |
| `aout2bin`, `aout2hex`, `aout2uf2` | Convert `ack.out` to raw binary, Intel HEX, or RP2040 UF2 (`-b` base address, `-B` boot blob, `-r` fill/size). |
| `cvmach` | Convert `ack.out` to macOS Mach-O (`osx386`, `osxppc`). |

---

## Build System and Test Runner Parameters

ACK uses GNU `make` (`gmake` on macOS) as the front end to a Python/Ninja
build generator (`build/ab.mk` + per-directory `build.py` files).

### `make` variables

| Variable | Default | Description |
| --- | --- | --- |
| `PLATS` | `all` (`em44 em22` for `check-quick`) | Space-separated target platforms to build (for example `PLATS="em44 linux386"`). |
| `ACK_PLATS` | *(unset)* | Environment override for `PLATS`. |
| `OBJ` | `.obj` | Build output root; staged SDK files land in `$(OBJ)/staging`. |
| `CC` | system `cc` | Host C compiler (for example `CC=clang`). |
| `CFLAGS` / `LDFLAGS` | `-g -Os -fno-strict-aliasing ...` | Extra host compiler/linker flags. |
| `ACK_SANITIZE` | `0` | Set `ACK_SANITIZE=1` to build host tools with `-fsanitize=address,undefined -fno-sanitize-recover=all`. |
| `ACK_WERROR` | `0` | Set `ACK_WERROR=1` to treat compiler warnings as errors in strict-warning modules. |
| `NINJA` | `ninja` | Ninja invocation (for example `NINJA="ninja -j2"` to cap parallelism). |
| `PREFIX` | `/opt/pkg/ack` (`c:/ack` on Windows) | Installation destination for `make install`. |
| `DEFAULT_PLATFORM` | `pc86` | Default target compiled into `ack` when neither `-m` nor `ACKM` is given. |
| `ACK_A68_STEP_TIMEOUT` | `30` | Per-step timeout in seconds for the Algol 68S EM bootstrap. |

### Top-level `make` targets

| Target | What it builds or runs |
| --- | --- |
| `make check-quick` | Builds `+quick-tools` (`em22`/`em44` compilers, runtimes, and `em_int`) and runs `scripts/ack-test.py --suite quick`. |
| `make +common` | Builds all host front ends, optimizers, driver, linker, archiver, and object utilities. |
| `make +compiler` | Builds `+common` plus all platforms selected in `PLATS`. |
| `make +em-interpreter` | Builds and stages `em_int` (`util/int`). |
| `make +osxarm64` | Builds the opt-in Apple Silicon Mach-O64 preview on macOS. |
| `make check-arm` / `check-avr` / `check-wasm` | Runs the ARM, AVR, or WebAssembly verification suites. |
| `make check-sanitize` | Runs `scripts/test-compiler-sanitizers.py` under ASan+UBSan. |
| `make <dir>/+test` | Runs a component's unit/hardening test target (for example `util/ack/+test`, `util/ass/+test`, `util/int/+test`, `lang/cem/cpp.ansi/+test`, `lang/cem/cemcom.ansi/+test`, `modules/src/flt_arith/+test`). |
| `make install` | Builds `all` and copies `$(OBJ)/staging` into `$(PREFIX)`. |

### `scripts/ack-test.py`

Unified test runner mirroring CI tiers:

```sh
python3 scripts/ack-test.py --list
python3 scripts/ack-test.py --staging "$ACKDIR" --suite <name> [--suite <name>...] [--keep-going]
```

| Suite | Coverage |
| --- | --- |
| `controls` | Qualification negative controls, random-C harness self-tests, and build-input checks. |
| `quick` | Target data-model sync, driver language selection, Pascal/Modula-2/C regressions, and `em44`/`em22` qualification kit. |
| `arm` / `arm-random` | `linuxarm` codegen, target optimizer, register-argument ABI, and random-C differential checks under `qemu-arm`. |
| `cortex-m` | Thumb assembler/relocations, reset vectors, and QEMU bare-metal suites for `stm32f1`, `stm32f2`, `stm32f4`, and `microbit1`. |
| `linux-programs` | Cross-compiled ELF execution under QEMU user mode (`linux386`, `linux68k`, `linuxmips`, `linuxppc`). |
| `ncg` | Shared NCG register table, stale-load, and multi-architecture instruction-selection regressions. |
| `fortran-warnings` | Fortran 77 constant/label tests and compiler warning baseline. |
| `avr` | `atmega328p` driver probe and SDK tests. |
| `wasm` | WebAssembly target catalog, worker request/offline contracts, and TypeScript declaration checks. |
| `sanitize` | Host compiler sanitizer sweep (`scripts/test-compiler-sanitizers.py`). |
