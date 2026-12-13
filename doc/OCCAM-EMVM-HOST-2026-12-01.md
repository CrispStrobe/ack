# Occam on the compact EM host

The compact EM interpreter now has an additional native/Wasm host profile
with real files, pipes, descriptor flags, a clock, and native terminal
control. Occam passes 46 native controls and 31 paired native/Wasm controls
on the `emvm` target. The original UART-sized interpreter remains a separate
build with its existing ABI and resource limits.

## Build and invocation

```
AB_SANDBOX=no make util/emvm/+emvm util/emvm/+emvm_host plat/emvm/+all
ACKDIR=.obj/staging .obj/staging/bin/ack -memvm program.ocm -o program.out
.obj/util/emvm/+emvm_host/emvm_host program.out
```

The Wasm module uses stage key `stage-emvm-host`, normal Emscripten FS, and
the same CLI argument `program.out`. It is built from the normal native
recipe closure, including `modules/src/em_hostio`. It is a genuine compact
integer interpreter; it does not invoke the full interpreter or a shell.
The complete default host memory budget is 61,440 bytes. Words and pointers
remain 2 bytes, while Occam integers remain 4 bytes. Floating instructions
and images with another pointer model are explicitly rejected by both
native and Wasm controls.

The native host profile currently requires POSIX services and is not built
on native Windows. The ordinary `util/emvm/+emvm` target, its Windows build,
and the SDCC/STC UART build retain their separate dependency closure.

## Pointer differences in compact EM

[EM pointer subtraction](papers/em.md) takes its result width from the
instruction. Two addresses in one object can be 32,768 bytes apart even
though each pointer fits in two bytes. Both compact runners now subtract
in 32 bits. `SBS 4` preserves the full difference and `SBS 2` keeps the
low word. Pointer storage and the VM memory budget are unchanged.

The [regression](../scripts/test-emvm-pointers.py) checks seven distances
in a single 32,770-byte object at each width. It masks integer overflow
for the low-word cases and compares explicit values on the full EM22
interpreter and both compact runners at levels 0 through 4. The old
compact code returned −32,768 for +32,768 and +32,767 for −32,769 with
`SBS 4`. Run after building the compiler, full interpreter and both
compact runners.

```sh
python3 scripts/test-emvm-pointers.py --staging .obj/staging \
  --mini .obj/util/emvm/+emvm/emvm --host .obj/util/emvm/+emvm_host/emvm_host
```

## Real monitor behavior

The host profile implements MON3/4 read/write, MON5 legacy open, MON6 close,
MON8 create, MON10 unlink, MON19 signed 32-bit seek, MON35 time, MON41
dup/dup2, MON42 pipe, MON54 sgtty, MON60 umask, and the stable MON62/63 file
status/open extensions. Standard streams retain distinct stdout and stderr
on this host. File descriptors own duplicated host descriptors, so VM close
does not close the embedding process's original standard streams. The
64-descriptor limit agrees with the historical dup2 encoding's reserved
flag bit. Host memory is never exposed as a target pointer.

The shared full/compact EM file helpers translate target flags and errno
values, use atomic exclusive creation, preserve existing bytes and modes on
EEXIST, and implement both setting and clearing append/nonblocking flags.
The Emscripten implementation uses real shared FS stream descriptions and
checks actual pipe buffers and live writers before translating an empty
closed pipe to EOF. Tests verify these behaviors through real file bytes,
modes, duplicate descriptors, and empty/open/closed pipes.

Ordinary access-only `open(path, flags)` on `emvm` still calls MON5 with two
arguments. Extended flags use MON63 and an explicit third mode argument.
The same ordinary-open fixture is compiled once and run on both profiles:
the original runner reports unsupported MON5, and the new host reads the
real named file. A modern host does not silently replace the old target
ABI. Existing EM22/emvm console-seek controls also continue to pass on the
original runner.

Native sgtty requests translate to actual termios operations. The PTY gate
checks canonical/echo mode, newline conversion, retained signal handling,
VMIN/VTIME and restoration to TEXT. A browser has no native terminal modes;
known sgtty requests there return ENOTTY. Unknown modes and requests fail.
No successful browser terminal stub is used.

The host supplies real wall-clock time. The Occam NOW control rejects a
synthetic zero clock and then requires the clock to advance. Signals may
target only the VM's own process identity (virtual PID 1); arbitrary host
PIDs are unavailable. Host-signal-to-EM-trap callbacks remain unsupported
and report an error instead of accepting a dummy mapping. Process creation,
exec, argv construction and floating point are outside this compact host's
qualified contract; the full EM interpreter provides those wider facilities.

## Qualification and resource boundaries

```
python3 scripts/test-occam-runtime.py --target emvm \
  --staging .obj/staging --emvm-host .obj/util/emvm/+emvm_host/emvm_host \
  --output .obj/occam-emvm-native

node tests/wasm/occam-runtime-host.mjs --platform emvm \
  --ackdir .obj/staging --native-int .obj/util/emvm/+emvm_host/emvm_host \
  --package /path/to/wasm-package --output .obj/occam-emvm-wasm

python3 scripts/test-emvm-host.py --staging .obj/staging \
  --mini .obj/util/emvm/+emvm/emvm \
  --host .obj/util/emvm/+emvm_host/emvm_host --output .obj/emvm-compatibility
```

The native Occam gate includes nested PAR/ALT, real blocked-pipe guards with
both inherited blocking modes, byte/array arithmetic, finite binary input,
named-file roundtrips, a live PTY, bounds/deadlock diagnostics, and invalid
source rejection. The paired Wasm gate uses fresh bounded workers and exact
stdout, file-byte/mode and exit comparisons. Independent wrong oracles return
91, 71 and 95; malformed pointer models and floating instructions fail.

The embedded capacity probe compiles an actual `SKIP` program with the
short source name `minimum.ocm`. Its 4,030-byte image declares 796 data bytes.
The configured STC12 VM allocation is 768 bytes and rejects that image with
the interpreter's memory-capacity error. The configured STC15 VM allocation
is 1,536 bytes and executes this minimum program successfully. This is a
measured interpreter-memory result, not an 8051 hardware qualification or
an assertion that the complete console/PAR fixtures fit those boards.

The retained full receipts and source-bound index are under
`doc/audit/2026-12-01/occam-platforms/`:

- `mini-native.json.gz`: 46 native Occam controls.
- `mini-wasm.json.gz`: 31 paired native/Wasm controls.
- `mini-compatibility.json.gz`: old/new MON5 and configured-memory probes.
- `mini-legacy-console.json.gz`: four original compact-runner console checks.
- `mini-index.json`: source/stage hashes and exact Wasm build commands.
