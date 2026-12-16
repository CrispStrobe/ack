# W5: real mcg AArch64 high-address checkpoint

See the [Apple Silicon roadmap](ROADMAP.md) for the remaining platform gates.

## Experimental multi-file console build

On Apple Silicon, with staged ACK and `mcg` as below, run:

```sh
python3 tests/wide-model/w5/test-console-macos.py \
  --staging .obj/w5/staging --mcg .obj/w5/mach/aarch64/+mcg/mcg \
  --work .obj/w5/console
```

The default `make` and `make +compiler` builds omit the experimental
platform. Use a separate `OBJ` directory for W5 because release packaging
copies the entire staging tree. On Apple Silicon, `gmake OBJ=.obj/osxarm64
+osxarm64` explicitly stages the driver and runtime.

For a build without the test oracle, use `build-macos.py` with the same
options and append the `.c` inputs. It compiles each translation unit as
LP64, maps C `main` to the private `ack_main` entry, links with Apple tools
and prints the path to the verified, ad-hoc-signed `program`. The supplied
assembly files bridge Darwin's process entry and the fixed-signature
`w5_darwin_write` call. This is not an installed ACK platform or full libc.
The test checks exact output, empty output, argument/environment rejection,
and the C program's error return with stdout closed.

To exercise the installed driver, build `gmake OBJ=.obj/osxarm64
plat/osxarm64/+all`, then run `test-console-macos.py --installed --staging
.obj/osxarm64/staging --work <new-dir>`. Repeat with `--optimize` in a fresh
work directory. This calls `ack -mosxarm64 main.c other.c -o program`
directly. The driver delegates Mach-O assembly, linking and signing to Apple
tools via the staged `darwin.py` (requires macOS developer tools). The
startup shim and `w5_darwin_write` bridge are installed with the descriptor;
unbridged host symbols such as `setenv` and direct `read`/`write` are refused. On
macOS the build stages ACK's `strlen`, `memcpy`, `memmove` and `memcmp` as
separate runtime objects; the driver links only those needed by the user
objects. The installed test checks that all four are defined in the binary,
not imported from Darwin. The shared ACK stdio runtime supplies unbuffered
`stdout` and `stderr`, `puts`, `fputs`, `fputc`, `ferror` and `clearerr`.
The installed tests check binary output and independent stream errors with
stdout closed. `printf`, `fprintf` and `vfprintf` use ACK's integer formatter;
the tests check exact output and counts for integers, strings, width and
precision, `%zu` and `%p`, and a closed-stream failure. `snprintf` and
`vsnprintf` use the same formatter and are tested for zero-size buffers,
truncation, embedded NUL bytes and writes within the given bounds. The LP64
target also supports 64-bit `long long` and `%ll` formats, with tests at the
signed and unsigned limits. Apple Silicon supports `float` and binary64
`double`/`long double` in the packed ACK ABI, including arithmetic, casts,
and decimal `%f`, `%e`/`%E`, and `%g`/`%G` I/O. Decimal conversion uses
fixed-signature Darwin adapters in the C numeric locale; ACK still owns
format parsing, varargs, and stream I/O. The preview adapter limits floating
output precision to 128 and each scanned decimal field to 512 characters.
User archives are not supported yet.
Unbuffered `stdin`, `getchar`, `fgetc`, `feof`, `fgets`, `fread` and `fwrite`
use ACK's shared runtime. Tests distinguish EOF from a closed descriptor
and check unsigned bytes, bounded lines, partial elements, and exact binary
output on inherited streams. ACK's unbuffered `fopen`, `fflush` and `fclose`
also work with named files: the tests cover `rb`, `wb`, and `ab`, file
creation permissions, and high descriptor numbers. `fseek`, `ftell`,
`fgetpos`, `fsetpos` and `rewind` use 64-bit positions through the private
Darwin seek bridge. Tests cover offsets beyond 4 GiB, failure on a pipe,
and read/write transitions on unbuffered update streams. `ungetc` supports
one pending byte per stream, including before the first read and after EOF.
`scanf`, `sscanf`, `fscanf` and `vfscanf` use ACK's scanner.
Tests cover 64-bit integers, widths, scansets, EOF versus mismatch, and
stream lookahead. Numeric conversion uses ACK's own `strtol`/`strtoul`,
`strtoll`/`strtoull` and `errno` cell. Decimal floating scans accept `%f`,
`%lf`, and `%Lf` destinations; ACK's scanner still uses its legacy decimal
token grammar (not C99 hexadecimal or special-value tokens). Direct `strtod`
uses the Darwin converter and reports range errors in ACK's `errno`.
The Mach-O adapter drops unused switch descriptors after lowering them to
branches. If a descriptor is still referenced, its original packed layout
is retained. The installed suites check dense and sparse switches without
the previous linker warnings in both optimization modes.
ACK's `getenv` reads the inherited environment captured by
startup, without importing Darwin's `getenv` or `environ`. Environment
mutation is not supported. ACK's `atexit` handlers run in reverse
registration order on both `exit` and return from `main`. This uses the
shared ACK exit path. Streams default to unbuffered, but `setvbuf` can
select full or line buffering. Tests cover caller-supplied and allocated
buffers, delayed writes, newline and exit flushes, and closed stdout.
Include `<stdlib.h>` to use `malloc`, `calloc`, `realloc` and `free`.
The header routes them through fixed-signature bridges to Darwin's heap;
this does not expose Darwin's thread-local `errno` to ACK code.
`qsort` and `bsearch` use ACK's implementations and call ACK-ABI
comparators. The tests cover nested sorts and 64-bit unsigned right shift.
ACK's `<strings.h>` provides `strcasecmp` and `strncasecmp`; their inputs
are converted to unsigned bytes before case folding with ACK's `tolower`.
The staged `<string.h>` runtime includes copying, concatenation, scanning,
tokenization and `strdup`. The tests cover bounds, high bytes, and a
synthetic `strdup` length above 4 GiB without allocating a large buffer.
`setlocale`, `localeconv`, `strcoll` and `strxfrm` support ACK's C locale
only. `strerror` and `perror` use ACK's error table and `errno` cell;
Darwin errors are not propagated into that cell by the OS bridges.
`--driver` remains available to
test only the staged compile-to-assembly path with the test linker.

`run.py` compiles `probe.c` with ACK (`-mem44 -Vl8.8p8.8 -c.k`) and feeds the
compact EM to `mach/aarch64/+mcg`. The decoder checks the input but its output
is not used to generate code. The ELF oracle only translates section, data,
alignment and export directives, then assembles and links mcg's instructions.
`start.s` initializes the packed EM stack cursor and exits with the generated
probe's return value; it does not pass, return or dereference the test pointer.

The oracle checks for `R_AARCH64_ABS64` against `_w5_target` and checks the
entire linked slot in both images. The generated caller loads the slot,
passes the pointer to a separately generated function, then dereferences its
returned pointer. The control changes just that first `ldr xN` to `ldr wN`.
The high object is at `0x100200000`, the aligned slot is at `0x100200008`, and a distinct
read-only value is mapped at the low alias `0x200000`. Both images preserve the
same relocation. Real `qemu-aarch64` exits 73 for the wide path and 91 for the
truncation control, with empty stdout and stderr in both cases. The same test
requires explicit refusal of 4/4 input.

## Hosted checks

For a local preview archive, package the explicit `osxarm64` staging tree
with `scripts/package-release.py --host darwin-arm64 --staging <stage>`.
Then run `scripts/check-relocated-package.py --osxarm64-preview --staging
<stage> --manifest <manifest> --output <receipt-dir>` with Python 3.12 or
newer. Use a dedicated, idle staging tree: the checker temporarily hides
it, then restores it. It runs the installed console suite from the extracted
archive in both modes. This is opt-in and does not publish a release.

Run the console suite locally for ordinary changes. On a PR touching W5,
adding `ci:aarch64` requests only the Linux prototype job. Manual dispatch
of the [AArch64 prototype workflow](../../../.github/workflows/w5-aarch64.yml)
can select Linux, Apple Silicon, or both. Routine PR updates do not run
either prototype job. Both hosts check the generated Ninja graph for
default and explicit builds.
Linux uses ACK to generate AArch64 instructions
and external tools to assemble, link and execute the two high-address
cases. The macOS job requires arm64. It checks the signed Mach-O pointer
relay above 4 GiB and saves the assembly and relocation listing. It also
runs the installed console suite, including all six ABI refusals, once
with default options and once with `-O`. The Apple tools remain required.

`osxarm64` is native-only. The Linux job also checks the existing Wasm
target inventory and data models. Neither job publishes a package.
The separate release check runs the ACK host SDK on Apple Silicon.

## Reproduce

From the repository root with GNU make, Lua, Ninja and Python with `libconf`:

```sh
mkdir -p .obj/w5/tmp
export TMPDIR="$PWD/.obj/w5/tmp"
gmake OBJ=.obj/w5 PREFIX="$PWD/.obj/w5/staging" LUA=lua \
  NINJA='ninja -j6' AB_SANDBOX=no +common plat/em44/+bootstrap mach/aarch64/+mcg
ulimit -c 0  # The mcg fatal diagnostic uses abort().
python3 tests/wide-model/w5/run.py --staging .obj/w5/staging \
  --mcg .obj/w5/mach/aarch64/+mcg/mcg --work .obj/w5/native
```

The default oracle expects Clang, LLD, `llvm-readelf` and `qemu-aarch64` on
PATH. Use a fresh `--work` path per run. On macOS, use the offline inputs
from the W1 worktree's `tests/wide-model/w1/README.md` read-only. With those
paths in a sibling `ack-em44w-w1` checkout, replace the `run.py` command with:

```sh
w1="$PWD/../ack-em44w-w1"
vm="$w1/.obj/w1-vm"
zig="$w1/.obj/w1-tools/zig-aarch64-macos-0.15.2/zig"
export ZIG_LOCAL_CACHE_DIR="$PWD/.obj/w5/zig-cache"
export ZIG_GLOBAL_CACHE_DIR="$PWD/.obj/w5/zig-global-cache"
python3 tests/wide-model/w5/run.py --staging .obj/w5/staging \
  --mcg .obj/w5/mach/aarch64/+mcg/mcg --work .obj/w5/native \
  --cc "$zig cc -target aarch64-linux-musl" --ld "$zig ld.lld" \
  --readelf /opt/homebrew/opt/llvm/bin/llvm-readelf \
  --qemu "python3 $w1/tests/wide-model/w1/qemu-vm.py --kernel $vm/vmlinuz --busybox $vm/root/bin/busybox.static --qemu-user $vm/root/usr/bin/qemu-aarch64 --system $w1/.obj/w1-va-hvf"
```

`--system` can be omitted if the default QEMU system emulator boots within
its timeout. The wrapper only accelerates the outer VM; the ELF still runs
under Linux user-mode QEMU inside it. RED was the pre-W5 MIPS mcg on the same
4/8 input: `type mismatch: parent IR $41 wanted I, child IR provided L`.
After adding pointer-sized address roles, the rebuilt MIPS mcg emitted
byte-identical output on a corresponding 4/4 pointer tracer, and rejected
4/8 at the model message. Thumb and AVR mcg also built; Thumb emitted assembly
for the same 4/4 tracer.

## Boundary

`x28` is the packed EM stack cursor, distinct from the aligned architectural
SP. The callee preserves the incoming cursor as its argument base. Eight-byte
values use X registers; four-byte values use their aliased W views. This is
an internal ACK convention, not general AAPCS64, and the test qualifies one
scalar direct call shape. It does not qualify generic arithmetic, spills,
variadics, aggregates, generic libc calls or a platform ABI.
Address materialization uses the normal AArch64 ADRP reach; the text and
high data are within range. No ACK native assembler, `RELO8` link path,
ELF64 writer or installed platform is exercised here.

## Native macOS feasibility check

On Apple Silicon, build the same ACK C leaf and pointer relay as a Mach-O:

```sh
python3 tests/wide-model/w5/run-macos.py --staging .obj/w5/staging \
  --mcg .obj/w5/mach/aarch64/+mcg/mcg --work .obj/w5/darwin
```

The test adapts only ACK's assembly directives and the spelling of the page
relocations for Apple's assembler. It requires the Mach-O pointer relocation
against `_w5_target`, links with Apple's linker, and applies and verifies an
ad-hoc signature. The Darwin entry checks the live target address is above
4 GiB even after ASLR, then sets up ACK's private `x28` convention. The signed
binary runs directly and exits 73 with no output. The entry adapter does not
pass the pointer to the generated relay or dereference it; both operations
are done by code from `mcg`. This is not an installed `-mosxarm64` target or
an ACK Mach-O writer.

Add `--mixed` with a fresh `--work` directory to test two nested ACK calls
with packed arguments at offsets 0, 4, 12 and 16. The inner leaf selects the
potentially unaligned pointer at offset 4; the native result is 73. Rerun
with `--mixed --other-pointer` to select the pointer at offset 16 instead;
the native result must be 91. Add `--negative-offset` to that run to load a
relocated pointer to the second element and step back to the first (exit
19). This path uses ACK's eight-byte `ngi` and `ads`, including a local
read-only constant addressed by a Darwin page-relocation pair. The
integers exercise packing and forwarding,
not arithmetic or integer value comparisons. This fixture has only been
qualified on Apple Silicon. Use `--mixed --other-pointer --dynamic-index=N`
with `N` set to `-1`, `0`, or `1` to load a volatile signed index, extend
it from 32 to 64 bits, scale it, and pass the resulting pointer through the
same nested calls. The expected exits are 19, 91, and 57, respectively.
The negative case exercises sign extension rather than zero extension.

Use `--pointer-difference=forward` and `--pointer-difference=reverse` with
fresh workdirs to subtract two relocated pointers in the same array of
12-byte structs. The ACK code must return +3 or -3 in `x0`; the test entry
checks the full signed 64-bit result before returning a process status.
This exercises `sbs 8` and `dvi 8` on ordinary, defined C pointer
differences. It does not test EM division traps or differences across
allocations.

## Native indirect calls

Use `--indirect-call=read` and `--indirect-call=alternate` with fresh
workdirs. ACK calls a void store, a pointer-returning relay with packed
4/8 arguments, and an integer-returning function through volatile function
pointer slots. The test checks their Mach-O relocations and three `blr xN`
instructions. The normal callee reads the stored 73 through the returned
pointer; changing only the last slot's relocation selects a callee that
returns 91. These are fixed-signature ACK-to-ACK calls, not calls through
function pointers to Darwin libc.

## Native byte loads and stores

Run `--byte-access=signed` and `--byte-access=unsigned` in separate
workdirs. ACK stores `0x81` through a relocated 64-bit pointer. The Darwin
`write` bridge exposes the complete five-byte buffer, including the
unchanged bytes surrounding the store. The entry compares the full 32-bit
return against -127 for a signed load or 129 for an unsigned load, since
both would have the same low-byte process status.

Run `--halfword-access=signed` and `--halfword-access=unsigned` to repeat
that check for a two-byte store of `0x8102`. The native entry compares all
32 bits of the promoted return, and the write bridge verifies the exact
six-byte output including both guard halfwords.

## Native ACK `strlen`

Run `--strlen=embedded-nul` and `--strlen=empty` in fresh workdirs. The
fixture compiles the repository's unmodified ACK `strlen.c` with the LP64
CPP and compiler descriptor and calls the resulting routine, not Darwin's
`strlen`. The native entry checks the full 64-bit `size_t` result: 3 at the
start of the buffer and 0 when the relocated pointer starts at its NUL.
The bytes after the NUL ensure that scanning past it gives a wrong result.
This covers the byte loop and equality branching, not general C control flow.

## Native ACK `memcpy`

Run `--memcpy=binary` and `--memcpy=empty` with fresh workdirs. These compile
the unmodified ACK routine as LP64. The three-byte copy includes a NUL and
high-bit bytes; the oracle compares all five destination bytes, including
both guards. The zero-length case must leave all five bytes unchanged. Both
compare the complete returned pointer against the original destination
above 4 GiB. The fixture exercises bounded integer and pointer spills,
including a pointer kept live across the Darwin `write` shim. It does not
qualify stack-to-stack moves, stack swaps or nonlocal frames.

## Native ACK `memmove` and `memcmp`

Run `--memmove=left` and `--memmove=right` in separate workdirs. The
unmodified ACK routine moves overlapping bytes in both directions within
one buffer above 4 GiB. Check the complete buffer and the full returned
destination pointer. Run `--memcmp=equal`, `--memcmp=greater`, and
`--memcmp=less` to check the signed result for a common prefix containing
NUL and for both orders of a high-bit byte mismatch. These compile ACK's own
LP64 routines; only the output oracle uses Darwin `write`.

## Native Darwin argument entry

Run `--argv` in a fresh workdir. The test `_main` receives real Darwin
process arguments, checks that `argv` is above 4 GiB, and packs `argc` at
offset 0 and `argv` at offset 4 in a 16-byte aligned frame. ACK C selects
`argv[argc - 1]` and adds its first unsigned byte to `argc`. Three runs of
the same binary cover distinct counts and strings, including a high-bit
byte. This tests the argument bridge, not a general Darwin startup or
environment implementation.

Run `--startup` to pass Darwin's third argument (`envp`) as well. The
entry checks both vector addresses above 4 GiB and packs `envp` at offset
12 without changing the `argc` or `argv` offsets. ACK C checks the real
vector terminators, handles an empty environment and reads two different
values of `X` on separate runs of the same binary. Wrong argument and
environment names give distinct failure results. This is test startup
glue, not a platform descriptor or a replacement for libc initialization.

Run `--getenv` to exercise ACK's own `environ`, `getenv`, and `strncmp`
with this entry. The fixture renames the ACK symbols so the Mach-O cannot
accidentally call the Darwin implementations. It tests empty environments,
a nonmatching prefix (`XY`), lookup after skipping that prefix, a changed
value, and an existing variable with an empty value. It does not test
environment mutation or automatic publication of `environ` by a platform.
This also guards against sharing a spill slot between the original key and
the scan cursor while both are live: the old allocator returned 23 (missing)
instead of 65 for `XY=Z X=A`. AArch64 selects per-value spill homes; narrow
backends retain their existing policy. AArch64 supports same-width copies
between spill slots; cycles that require swaps involving spill slots remain
unsupported.

## Native ACK packed variadic calls

Run `--varargs=forward`, `--varargs=reverse`, and
`--varargs=wrong-sentinel` in fresh workdirs. The LP64 fixture uses ACK's
own `<stdarg.h>` and the real AArch64 `mcg` backend. After a named word,
`va_arg` fetches pointer, word, pointer, word at offsets 4, 12, 16, and 24
in the 28-byte packet. Reversing only the two relocated pointers changes
the full 32-bit return from 54 to -54; changing only the tail word triggers
the callee's sentinel check (95) before either dereference. This verifies
ACK-to-ACK variadic calls, not Darwin's public variadic ABI.

## Native Darwin `write` bridge

```sh
python3 tests/wide-model/w5/run-macos.py --staging .obj/w5/staging \
  --mcg .obj/w5/mach/aarch64/+mcg/mcg --work .obj/w5/darwin-write --libc-write
```

ACK-generated C packs `fd`, `buffer`, and `count` at offsets 0, 4, and 12
from `x28`. The private `_w5_darwin_write` adapter loads `w0`, `x1`, and `x2`
from that packet and tail-calls libSystem's `_write` with aligned SP. The C
caller supplies the pointer from a relocated slot; the native entry checks
the target is above 4 GiB at runtime. The libc `ssize_t` result in `x0` is
returned through the generated C function, and the native entry checks all
64 bits are in range before exposing the result as an exit status.

The normal case returns 7 and writes exactly `b'ACK\x00W5\n'` with empty
stderr. A control reuses the same generated code and relocation but
decrements only the adapter's outgoing count: it returns 6 and writes
exactly `b'ACK\x00W5'`, also with empty stderr. The byte after the requested
span is not printed. This shim covers only `write(int, const void *, size_t)`;
it is not a generic Darwin ABI bridge and does not qualify stdio, error
handling, variadics, aggregates, or stack-passed native arguments.
