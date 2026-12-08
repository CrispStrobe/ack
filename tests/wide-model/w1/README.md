# EM44W W1: first native slice

**Partial W1, not qualification.** ACK compiles both `hello.c` and the separately
archived `message.c` to compact 4/8 EM. `em_decode` supplies the textual input
to a disposable AArch64 lowerer. Clang's assembler and LLD consume the generated
assembly, not the C sources. Only `_start` and the Linux `write`/`exit` syscall
bridge are handwritten. The archive contains one ACK-origin 4/8 EM module,
not a wide build of ACK libc. There is no `printf` in this slice.

## Reproduce

From the repo root, with the ordinary staged compiler, decoder and assembler:

```sh
python3 tests/wide-model/w1/run.py --staging .obj/full/staging --work .obj/w1-front
```

If these are not staged, on macOS with GNU make, Lua, Ninja and `uv` installed:

```sh
mkdir -p .obj/full/tmp
uv pip install --target .obj/full/py libconf==2.0.1
TMPDIR="$PWD/.obj/full/tmp" PYTHONPATH="$PWD/.obj/full/py" \
  gmake OBJ=.obj/full PREFIX="$PWD/.obj/full/staging" LUA=lua \
    NINJA='ninja -j8' AB_SANDBOX=no +common plat/em44/+bootstrap +em-interpreter
```

Use a **new** `--work` directory each time. The frontend check expects the default
`-mem44 -c.k` to emit `mes 2,4,4` and `-Vl8.8p8.8` to emit `mes 2,4,8`.
It also checks the widths of the pointer return, `ads`, and call cleanup. The
wrong C width fails the pointer-size assertion; existing `em_ass` on the 4/8
`.k` exits 1 with `Illegal pointer size`.

On Linux with Clang/LLD, `llvm-ar`, `llvm-readelf`, and `qemu-aarch64` on PATH:

```sh
python3 tests/wide-model/w1/run.py --staging .obj/full/staging \
  --work .obj/w1-native --native
```

`--link-only` is an alternative for inspecting ELF output, **not** an execution
receipt. Both native modes check the `.o` has `R_AARCH64_ABS64 w1_bytes + 1`,
link `message.o` through the archive (not directly), and verify the linked
8-byte slot contains that full symbol plus addend. The library then loads the
slot, adds one (`ads 8`), returns the resulting pointer, and the caller passes
it to `write`. The control changes only the slot load from `ldr x9` to
`ldr w9`; both ELFs retain the same relocated 8-byte slot. The low alias is
unmapped. Expect the good case to write `hello EM44W\n` and return the byte count
(exit 12); expect the truncated case to write nothing and exit 242 (low byte
of the Linux `-EFAULT` result).

### macOS: run Linux user QEMU in an offline AArch64 guest

`qemu-vm.py` boots an AArch64 Linux kernel in `qemu-system-aarch64` with a small
local initramfs containing static AArch64 BusyBox and **Linux `qemu-aarch64`**.
The guest runs that `qemu-aarch64` on the ELF and reports its actual stdout,
stderr and exit status. No networking, installed VM, guest disk, or root is
needed. The working local inputs were Zig 0.15.2 (as assembler/linker), Alpine
v3.23 `releases/aarch64/netboot/vmlinuz-virt`, `main/aarch64/busybox-static-1.37.0-r31.apk`
(extract `bin/busybox.static`), and `community/aarch64/qemu-aarch64-10.1.5-r0.apk`
(extract `usr/bin/qemu-aarch64`). Alpine package URLs may rotate; use the
corresponding current versions from the `main` and `community` indices at
`https://dl-cdn.alpinelinux.org/alpine/v3.23/`. The kernel and both executables
are inputs, not checked-in artifacts.

Example with the above paths and a Homebrew LLVM install:

```sh
export ZIG_LOCAL_CACHE_DIR="$PWD/.obj/w1-tools/zig-cache"
export ZIG_GLOBAL_CACHE_DIR="$PWD/.obj/w1-tools/zig-global-cache"
vm="$PWD/.obj/w1-vm"
python3 tests/wide-model/w1/run.py --staging .obj/full/staging \
  --work .obj/w1-receipt --native \
  --cc "$PWD/.obj/w1-tools/zig-aarch64-macos-0.15.2/zig cc -target aarch64-linux-musl" \
  --ar /opt/homebrew/opt/llvm/bin/llvm-ar \
  --readelf /opt/homebrew/opt/llvm/bin/llvm-readelf \
  --qemu "python3 $PWD/tests/wide-model/w1/qemu-vm.py --kernel $vm/vmlinuz --busybox $vm/root/bin/busybox.static --qemu-user $vm/root/usr/bin/qemu-aarch64"
```

## Local receipt

On macOS with QEMU system 11.0.2, Alpine `qemu-aarch64` 10.1.5-r0, Zig
0.15.2, and LLVM tools 23.1.6, the above command passed. `w1_bytes` was at
`0x100000158`; both images held `59 01 00 00 01 00 00 00` at `w1_slot`
(`0x100020220`). Linux user QEMU returned 12 and `hello EM44W\n` for the wide
load, and 242 with empty stdout/stderr for the single-instruction truncation.
`tests/wide-model/spec-check.py` (including `RELO8=24`) and the existing EM44
`tests/wide-model/run.py` also passed on the same staging build.

## Boundary and verdict

The lowerer accepts only decoded `mes 2,4,8`, the string/64-bit constant/pointer
records used here, zero-local procedures with known scalar signatures,
`loc/lde/lae/loi 8/ads 8/cal/asp/lfr`, and cemcom's unconditional return tail.
No general branch graph, locals, argument loads, structs, varargs, or general
ABI. The EM stack tracks 4/8-byte values; each occupies a 16-byte native slot
so AAPCS64 SP alignment is preserved, argument registers are loaded by EM
stack order, and integer vs pointer results use `w0` vs `x0`. This path emits
ELF relocations through an external assembler; it does not implement ACK
`RELO8`, change existing width guards, or qualify ACK object/loadfile support.

**Go for the next W1 experiment, not for W2 yet.** The split word/address
model raised no blocker for scalar calls and relocated global pointers, and
the high-pointer trace survives a real Linux syscall. The next obstacle is
lowering representative ACK `printf`/`va_list` and its runtime dependencies:
local/argument accesses, real control flow, and mixed-width varargs layout.
Time-box that experiment to a few engineer-days and measure it separately;
this slice does not exercise enough shared tools or runtime code to justify
revising the existing 8–12 engineer-week model estimate. No non-AArch64 ABI
or production stage is qualified.
