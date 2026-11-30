# Occam restoration: Linux/i386 qualification

The historical Occam frontend now builds with ACK's normal strict host compiler
flags. The restored driver route is `.ocm` → `lib/ack/em_occam`, with
`share/ack/linux386/liboccam.a` and headers in `share/ack/include/occam`.

The first qualification executes Linux/i386 binaries under `qemu-i386` at `-O0`
and `-O1`. It covers a console program and the original `use_prnt.ocm` and
`copy.ocm` sources: decimal arithmetic above 16 bits, procedures, parallel
processes, interprocess channels, nested/replicated process groups, and binary
file input including zero and `0xff` bytes. The two historical examples retain
their original source and expected output.

The frontend repairs include modern prototypes, real variadic diagnostics,
explicit local types, the broken `TRUE` keyword table entry, owned lexer string
storage, deterministic target-width constant folding, and nonzero status on
syntax recovery. No warning-suppression escape is added to its build rule.

The runtime retains the original stack-copy coroutine implementation. The
Linux/i386 adapter replaces obsolete `sgtty` and alarm-based reads with Linux
`fcntl` nonblocking reads and the kernel terminal-control ABI. It preserves
descriptor flags, supports buffered read-ahead and EOF, and yields to other
Occam processes while an external input is unavailable. File opening copies
Occam strings rather than modifying read-only constants; file-slot exhaustion
and invalid closes are checked.

Run the current controls after a native build that includes `linux386`:

```sh
python3 scripts/test-occam-runtime.py \
  --staging .obj/wasm/native/staging --output .obj/occam-runtime
```

This qualification does not yet establish a browser/WASM frontend build,
execution on physical i386 hardware, or runtime support on other platforms.
Those targets need their own channel adapter and coroutine/EM ABI evidence.
Historical `ALLOCATE`, `LOAD`, `PLACED`, and `PORT` syntax remains unimplemented
in the supplied grammar. Additional arithmetic, channel-selection, terminal,
and failure controls are being added in subsequent checkpoints.
