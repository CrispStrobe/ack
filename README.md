# Amsterdam Compiler Kit — CrispStrobe fork

ACK is a multi-language cross-compiler toolchain. C, Pascal, Modula-2, and ACK
BASIC share an intermediate representation (EM), optimizers, machine code
generators, linker tools, and target runtimes.

This fork develops ACK as a practical cross-development environment for
retrocomputers, with a longer-term route to browser-hosted compilation and
additional embedded machines. Current work concentrates on compiler correctness,
repeatable qualification, and usable native packages. Browser compilation,
WebAssembly application output, and new MCU ports are roadmap items.

**Start here:** [development plan](PLAN.md) · [documentation index](doc/README.md)
· [foundation audit](doc/AUDIT-2026-11-29.md) ·
[numerical and host repairs](doc/REPAIRS-2026-11-29.md) ·
[IEEE constants and signed zero](doc/IEEE-CONSTANTS-2026-11-30.md) ·
[package/release guide](doc/RELEASING.md)

## What is here

- The native `ack` compiler driver, four principal language frontends, shared
  compiler machinery, and numerous historical platform descriptions.
- Fork repairs to unsigned 64-bit numeric conversions, C constant handling,
  `printf` integer formatting, UTF-8 source-byte handling, platform headers,
  and BASIC integer FOR generation.
- Reviewed integer-format headers, `strtoll`/`strtoull`, maximum-width helpers,
  and `scanf` `hh`/`ll` support, with boundary and scanner sanitizer checks.
- Exact integer arithmetic for compiler decimal-literal conversion, with target
  rounding regressions, allocation diagnostics, and checked host-file failures.
- Explicit IEEE constant values, signed-zero propagation, and static `NAN` and
  `INFINITY` initializers for binary32/binary64 formats. The Linux i386/m68k C
  routes also select runtime comparisons that distinguish unordered operands.
- A scoped four-function `err`/`warn` interface and Pascal invalid-set recovery,
  with positive and negative regressions.
- Bounded i386/m68k runtime regressions and DOS86/CP/M compilation helpers with
  content-bound provenance. Compilation and guest execution remain separate
  qualification stages.
- Preserved upstream manuals, source history, license, and attribution.

The source tree is broader than the set of actively qualified routes. A backend
or platform directory does not by itself establish that applications run on a
particular machine. See the [audit](doc/AUDIT-2026-11-29.md) for revision-specific
results and limitations, and the [historical README](README) for the inherited
platform inventory.

## Build on Linux

The CI build uses GCC, GNU Make 4+, Ninja, flex, bison, Lua, Python 3, libconfig,
and pkg-config. One Debian/Ubuntu setup is:

```sh
sudo apt-get update
sudo apt-get install build-essential ninja-build flex bison m4 lua5.3 lua-posix \
    libconfig-dev pkg-config python3 python3-pip qemu-user
python3 -m pip install --target .obj/python-deps libconf==2.0.1
export PYTHONPATH="$PWD/.obj/python-deps${PYTHONPATH:+:$PYTHONPATH}"
make
```

`make` builds the configured platforms and the existing automated tests. Build
products stay under `.obj/`. Set `ACKDIR` to use the staged compiler directly:

```sh
export ACKDIR="$PWD/.obj/staging"
"$ACKDIR/bin/ack" -mlinux386 -ansi -o .obj/hello-linux386 examples/brickwright/smoke.c
qemu-i386 .obj/hello-linux386
```

The example should print `ACK smoke ok`. `qemu-i386` is used explicitly because
not every modern Linux host enables native 32-bit executable support. The m68k
route uses `-mlinux68k` and `qemu-m68k`.

Native tools need an existing writable temporary directory. Set `TMPDIR` when
the system default is unavailable; the driver and both assemblers use this
selection. Missing directories, denied access, full filesystems, and exhausted
file descriptors produce bounded failures. See the
[host temporary-file requirements](doc/HOST-TEMPFILES.md).

The default `make` target builds all configured platforms. To limit the normal
build, edit `PLATS` in the Makefile as its instructions describe; the inherited
build rejects a `PLATS=...` command-line override. For the established DOS/CP/M
subset, the helper below creates a derived Makefile without editing tracked
sources.

### DOS86 and CP/M compilation

```sh
python3 scripts/build-brickwright.py
python3 scripts/brickwright-smoke.py
python3 scripts/brickwright-basic-for.py
```

These commands produce eight language/platform smoke programs, twelve separate
BASIC regression/control programs, and JSON compile receipts under `.obj/`.
They do **not** execute those programs. The [integration plan](doc/BRICKWRIGHT-PLAN.md)
describes the consumer handoff and retained guest evidence. The helpers remain
useful independently of the hosted service.

### Windows and macOS

Windows builds use MSYS2 UCRT64; the [workflow](.github/workflows/release.yml)
records exact dependencies and creates an NSIS installer. The inherited build
skips CP/M on Windows. macOS and expanded Windows compiler qualification remain
available through the opt-in CI routes documented in the
[release guide](doc/RELEASING.md). Only claim a host supported by the qualification
attached to its particular package.

## Use the native compiler driver

The platform option is `-m<platform>`. The driver selects a frontend from the
source suffix:

| Language | Source | Example |
| --- | --- | --- |
| ANSI C | `.c` | `ack -mmsdos86 -ansi -o hello.com examples/brickwright/smoke.c` |
| Pascal | `.p` | `ack -mmsdos86 -o hello.com examples/brickwright/smoke.p` |
| Modula-2 | `.mod` | `ack -mcpm -o hello.com examples/brickwright/smoke.mod` |
| ACK BASIC | `.bas` | `ack -mcpm -o hello.com examples/brickwright/smoke.bas` |

Use `-c` for an ACK object, `-c.s` for assembly, and `-O` through `-O6` for
optimization. ACK objects use ACK's own format and cannot be mixed directly
with arbitrary host-compiler objects. Historical language suffixes and platform
details are described in the original manuals.

## Compatibility and limits

ACK's C environment starts from ANSI-era C; selected extensions do not make it a
complete C99 or POSIX implementation. In particular:

- `NAN` and `INFINITY` are float-typed compiler constants and can initialize
  static objects with IEEE binary32/binary64 formats. The folder represents
  quiet NaNs and signed infinities explicitly, preserves signed zero, and
  rounds an overflowing source type before widening it. Nonfinite constant
  casts to integers and unsupported special-value formats are diagnosed.
  C runtime NaN comparisons use dedicated helpers selected only by the
  linux386/linux68k platform descriptions; this leaves the historical EM
  comparison ABI in place for other languages and platforms. See the
  [implementation and exact qualification scope](doc/IEEE-CONSTANTS-2026-11-30.md).
  This does not add floating-environment control, signaling NaNs, NaN payloads,
  directed rounding, or full C99/IEC 60559 conformance.
- `powl` delegates to the double-precision `pow` implementation. It supplies the
  interface at the precision of the current runtime, not additional precision.
- UTF-8 bytes are accepted in source strings/comments; ACK's byte-sized
  `wchar_t` and wide literals do not implement Unicode decoding.
- Unsigned 64-bit conversions are specifically exercised on linux386/linux68k;
  this is not a promise that every backend implements every `long long` operation.
- Compiler decimal-literal conversion uses exact integer arithmetic, followed
  by the C frontend's target rounding pass for binary32 and binary64. The emitted
  values are exercised on linux386/linux68k at default optimization and `-O6`.
  The shared 64-bit intermediate uses round-to-odd; its finite exponent range,
  frontend token limits, and resource behavior are described in the
  [numeric regression notes](tests/cuf64/README.md). IEEE EM emission also
  rounds to nearest, with ties to even, before packing bytes. This does not
  replace runtime libc parsing or establish correctly rounded Modula-2 arithmetic.
- `err.h` supplies `err`, `errx`, `warn`, and `warnx`. This subset omits the BSD
  program-name prefix and `va_list` entry points; see its
  [exact compatibility scope](tests/err/README.md).
- The DOS/CP/M evidence qualifies named fixtures at named compiler/emulator
  revisions. CP/M floating point in that route is unsupported, BASIC integer
  overflow remains a limitation, and DOS floating execution needs a suitable
  x87 implementation.

Language dialects and historical deviations matter. Consult the
[language manual index](doc/README.md#language-references) before treating a
source-rejection result as a compiler bug.

## Run the focused regression checks

After building the compiler:

```sh
python3 scripts/test-brickwright-smoke.py
python3 scripts/test-brickwright-basic-for.py
python3 scripts/test-native-numerics.py
python3 scripts/test-decimal-conversion.py
python3 scripts/test-ieee-emission.py
python3 scripts/test-em-float-transport.py
python3 scripts/test-m2-specials.py --platform linux386
python3 scripts/test-m2-specials.py --platform linux68k
python3 scripts/test-host-subprocess.py
python3 scripts/test-host-tempfiles.py --ack .obj/staging/bin/ack
python3 scripts/test-stdlib-conversions.py
python3 tests/inttypes/check-native.py
python3 tests/err/check.py --native
bash scripts/check-c-runtime.sh
python3 tests/frontend/check.py --ack .obj/staging/bin/ack --platform linux386 --runner qemu-i386
python3 tests/frontend/check.py --ack .obj/staging/bin/ack --platform linux68k --runner qemu-m68k
```

The first two commands test receipt behavior using simulated drivers. The native
checks exercise algorithms, header configurations, and injected failures with
sanitizers; their adapters do not qualify a target ABI. The temporary-file check
also links real programs with the staged compiler. The runtime and frontend commands
compile and execute real target programs with time limits. Runtime diagnostic
artifacts are retained by the associated workflow.

## Packages, contributions, and direction

CI produces compiler packages and source/checksum manifests. Versioned releases
use explicit immutable tags; ordinary branch builds do not publish a release or
move a shared `dev` tag. Follow the [release guide](doc/RELEASING.md) to retrieve,
verify, and use a package.

The [plan](PLAN.md) organizes work into scoped lanes with definitions of done:
correctness, documentation/releases, capability catalogs, four-language corpus
research, browser-hosted compiler stages, separate EM/Wasm execution research,
new machines, and a portable cross-language application API.

For fixes, include a minimized reproducer, exact source/target/optimization
settings, observed and expected behavior, and a regression oracle. Link corpus
findings without copying third-party sources unless their license permits it.
Record which stages were actually tested.

ACK originated at the Vrije Universiteit, Amsterdam and has been maintained by
many contributors, including the [upstream project](https://github.com/davidgiven/ack).
See [Copyright](Copyright) for the license and notices, and [README](README) for
the preserved historical introduction.
