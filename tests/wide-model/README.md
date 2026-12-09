# Wide-model slice and specification gate (PLAN P2-3, M3)

Checks in this directory:

* `slice.c` — a C program that keeps exact 64-bit values and does pointer
  arithmetic, built for the **existing** EM44 path (`mes 2,4,4`: 4-byte
  words, 4-byte pointers). It is the proof that the current model can run
  64-bit *values* today, and that its pointers are not 64-bit.
* `spec-check.py` — the gate for the model *specification*
  (`doc/WIDE-EM-SPEC.md`): `RELO8`/`HF_WIDE` numbering, the pointer-sized
  mnemonic list against `h/em_table`, and `stdint.h`'s 2/4/8-byte pointer
  types.
* [`c-lp64.py`](c-lp64.md) — W4's first LP64 header probe, with host `cc`,
  the stock EM44 4/4 control, and an explicit compile-only LP64 descriptor
  plus direct ACK CPP/cemcom. Runs both ACK LP64 outputs in the bounded VM
  and distinguishes a front-end layout override from CPP model selection.
* [`c-llp64.py`](c-llp64.md) — ACK LLP64 header and raw EM checks with a
  Clang Windows cross-target oracle, plus an independent bounded VM witness
  for signed indexing and pointer return through a high guest stack.
* [`printf-wide.py`](printf-wide.md) — ACK's real integer formatter for
  `%zu` and `%p` with high-bit values and adjacent arguments. Uses the W1
  test lowerer, external ELF tools and AArch64 QEMU, not a Windows runtime.
* `object-link.py` — independent ACK object fixtures and a Python oracle for
  a two-module `RELO8` link. It checks all byte/word orders, a carry out of
  bit 31, PC-relative and modular addends, 32-bit container bounds and symbol
  values, malformed records, mixed-mode refusal and narrow reader refusal.
* `loadfile.py` — hand-encoded compact EM fixtures and an independent
  loadfile decoder for `em_ass --wide`. Includes cross-module relocation,
  eight-byte data/instruction pointer records, a high logical data offset
  in a tiny file, explicit invalid-input refusals and byte-identical narrow
  controls. Default `em_int` runs the narrow controls and refuses 4/8.
* `stack-backing.c` / `stack-bounds.py` — the checked narrow stack and
  shadow backing (Phase A increment). The C witness links the real
  `util/int` library and compares bytes and shadow bytes with literal oracles
  at the last backed guest byte, the last full pointer slot, a slot reached
  after the array grows, and the range predicates at the top, one past it and
  a wrapping `UINT64_MAX` span; it also checks that a checked access with a
  wrapping span traps instead of dereferencing. The Python gate builds and
  runs that witness, then rebuilds `stack.c` with the pre-change
  `a + n - 1 <= ML` rule as a mutation control that must fail the overflow
  checks and must dereference out of bounds.
* `pointer-slots.c` / `pointer-slots.py` — independent byte oracles for
  2/4/8-byte LE slots, both host directions, and the real 2/2, 2/4 and 4/4
  stack/data pointer loads and stores. Checks top bits, unaligned slots,
  legacy truncation, protection, shadow tags and short spans. Separate
  wrong-order and low-half-only mutations must fail the load and store oracles.
* `text-fetch.c` / `text-fetch.py` — the checked big-endian operand decode
  (Phase A increment). The C witness links the real `util/int` library and
  checks 1/2/4-byte big-endian assembly, explicit sign extension at both
  boundaries of each width, negative and positive shorties, the escape byte,
  and the span table at the first byte, the last full operand and one past
  each limit; five refused fetches must trap with `EBADPC`, exit 1 and the
  matching warning number (173 fragment, 172 text). The Python gate builds
  and runs that witness, then rebuilds `textfetch.h` with the pre-change
  unchecked fetch as a mutation control that must fail the span checks and
  read outside the text segment (ASan under `--sanitize`).
* `text-extent.py` — hand-built narrow loadfiles (not `em_ass`) placed
  exactly on procedure and text boundaries: a normal program whose last
  operand ends at `DB`, the same in a procedure followed by another, a
  two-byte `loc` crossing the fragment end into the next procedure, one
  crossing `DB`, a bare `SECONDARY` opcode as the last byte, and
  big-endian/sign-extension exit-status cases. All for 2/2, 2/4 and 4/4;
  `--baseline` also requires the pre-change interpreter's status and trap
  diagnostic (with the debug `INR` counter normalized).
* `fra-transfer.c` / `fra-transfer.py` — checked function-result transfer
  (Phase A increment). The C witness links the real `fra.c` and `stack.c` and
  compares both Function Return Area copies with literal bytes and per-byte
  shadow tags for 2/2, 2/4 and 4/4: the legacy `max(sz, wsize)` stack motion,
  the "shadow undefined beyond `FRASize`" rule, a result ending exactly at the
  last backed guest byte, a zero-size transfer and a wider area. Four refused
  transfers (a pop wider than `FRALimit`, a push wider than it, a pop whose
  span runs past the backed top, and `newLB` with a Return Status Block that
  does not fit) must trap with the specific diagnostic. Four mutations, one
  per check, must then perform the transfer or die in the sanitizer.
* `rtt-result.py` — real narrow calls, results and handled traps, assembled
  with the staged `em_encode`/`em_ass` for 2/2, 2/4 and 4/4: a caller local's
  address relayed through two frames (matching tag 42, changed tag 0), a
  `SIG`/`TRP` trap handled by a guest `RTT` that returns to the interrupted
  code (status 33), and the same handler overwriting the trap frame's saved
  `FRASize` before `RTT`, which must be refused with `EMEMFLT` (exit 1)
  instead of copying past the area and the stack. `--baseline` replays the
  images on a pre-change interpreter, and `--interpreter` runs a sanitized
  `em_int` build.
* `diagnostic-slots.c` / `diagnostic-slots.py` — width-aware diagnostic
  pointer slots (Phase A increment). The C witness links the real `util/int`
  library and drives the real stack, GDA, heap and Function Return Area views
  with exact-size backing, one tagged pointer slot per segment, a cut tag run
  at the end of the stack and the heap, and a shortened `FRASize`. 2/2, 2/4,
  4/4 and 4/8 (the last only proves the display has no width assumption) must
  show the full little-endian slot and nothing else bracketed; partial slots
  fall back to the byte view; `FRASize` larger than `FRALimit` must not read
  past the area. `--baseline-source` rebuilds the witness from a pre-change
  `dump.c`/`memdirect.h` (a RED control that shows the low half of a 4/8 slot
  and reads past the area), and `--baseline` requires `LOG=1` logs of real
  nested-call images to be byte-identical to a pre-change `em_int`.
* `interpreter.py` — executes real assembler output with `em_int --wide`.
  Checks full-width pointer comparison against a low-half-only control,
  an independent relocated-pointer load, malformed-input and unsafe-address
  refusals, and exact output and exit statuses.
* `call-frame.c` / `call-frame.py` — the shared call path's procedure-index and
  saved-frame checks (Phase B precursor). The C witness links the real
  `proctab.c`, `text.c`, `rsb.c`, `do_proc.c`, `stack.c` and `fra.c`: a real
  `call()` must lay down an RSB whose saved PI/PC/LB, code word and LIN are the
  caller's for 2/2, 2/4 and 4/4, `poprsb()` must restore exactly those
  registers and the argument base, and a garbled code word must stay the
  legacy return value. Eleven refused accesses — negative or too-large
  procedure identity, `newPC` before any procedure, an entry at the text end,
  an unbacked RSB, bad saved PI/PC/LB, and negative or unaligned local-area
  sizes — must end in the specific trap or load-time fatal. `--mutate` removes
  one check at a time and must reach the marker (or, for the two index checks,
  report the out-of-bounds table read under `--sanitize`).
* `call-tracer.py` — the Phase B direct-call witness as an executable fixture.
  Assembles the audit's exact 4/8 multi-procedure image, decodes it without
  ACK (header, procedure table, entry) and requires the *current* RED: both
  the legacy reader and the bounded wide runner refuse it with a diagnostic,
  never status 255. `--wide-expect 255` is the GREEN gate: it runs the same
  image under `em_int --wide-shared`, requires 255 with empty output, and
  covers the three value controls, the extra single-instruction refusals
  (budgets, widths, frames, spills, branches) and the wide-header field checks.
  The narrow mirrors of the same control shape run today for 2/2, 2/4 and 4/4
  (255, and 0 for a changed tag or equal constants) and a negative procedure
  identity must be refused instead of indexing the table.
* `startup-argv.py` — Phase C bounded startup witness. Checks packed
  4/8 `argc`/`argv`/empty `envp` across a direct call, real argument bytes,
  vector terminators, data and stack capacity, a guest stack address above
  4 GiB and unchanged mode/monitor refusals. Does not run the wide C runtime.
* `startup-c-argv.py` — the C-compiled Phase C witness. Builds
  `startup-c-argv.c` (`int main(int argc, char **argv)`, `-mem44
  -Vl8.8p8.8 -O`), decodes the compact EM it emits, prepends a five-
  instruction entry that forwards `argc`/`argv` to `$main`, and checks
  changed-input statuses plus independent fixtures for `loi 1`, `loi 8` and
  `adi 4`. The hand-written entry is a test shim; ACK C startup, `environ`
  and the `exit` runtime are not covered.
* `procedure-order.py` — checks a real assembler-emitted procedure table
  with a forward call, non-monotonic start offsets and a nonzero `ENTRY`.
  Verifies distinct callee results, final-fragment padding in text order,
  ambiguous and out-of-range descriptor refusals, and 2/2, 2/4, 4/4 mirrors.
* `startup-exit.py` — preprocesses unmodified `head_ac.e` with ACK CPP for
  4/8 and links it with ACK-compiled `startup-c-argv.c` and `environ.c`.
  One image retains the **test-only** `$exit` shim as a control. The other
  links and executes actual libc `exit.c` and EM `_exit.e` with null
  callback slots. The shared runner executes the guest null checks and
  returns the low status byte at the sole status-only monitor leaf,
  without dispatching a host monitor call. Reached callback calls and a
  reached return from the exit relay are refused. No callback execution
  or I/O is qualified. Both startup images supply an unused `_end` marker.
* `startup-stdout.py` — links real ACK startup and the no-callback exit
  closure with an ACK C caller and unmodified EM `write.e`/`errno.e`.
  Verifies exact stdout from guest argv, binary bytes and the full
  8-byte write result, the cumulative 256-byte limit, and refusal of
  other descriptors, unavailable data, other monitor selectors and a
  changed write continuation. This is not guest stdio or a general monitor.

## Running

```
# bounded ACK stdout with real startup and exit, native staging
python3 tests/wide-model/startup-stdout.py --staging .obj/w2/staging

# the slice: builds with the staged ack, runs under em_int, compares stdout
# with a Python oracle and rejects a deliberately wrong oracle
python3 tests/wide-model/run.py --output .obj/wide-model/report.json

# the specification gate: no build needed, host cc for the header probes
python3 tests/wide-model/spec-check.py

# W2 object gate: native ACK tools (GNU make, libconf available to Python)
gmake OBJ=.obj/w2 PREFIX="$PWD/.obj/w2/staging" NINJA='ninja -j4' \
  util/led/+led util/amisc/+ashow util/amisc/+aout2bin
python3 tests/wide-model/object-link.py --led .obj/w2/util/led/+led/led \
  --ashow .obj/w2/util/amisc/+ashow/ashow \
  --aout2bin .obj/w2/util/amisc/+aout2bin/aout2bin

# W2 loadfile-emission gate (requires a host with 64-bit long)
gmake OBJ=.obj/w2 PREFIX="$PWD/.obj/w2/staging" NINJA='ninja -j4' \
  util/ass/+all +em-interpreter
python3 tests/wide-model/loadfile.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int
python3 tests/wide-model/interpreter.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int

# Phase A stack/shadow backing (interpreter library must be built first):
# builds and runs the witness, then the mutation control; --sanitize adds
# ASan/UBSan to the witness and the mutated stack.c.
python3 tests/wide-model/stack-bounds.py --obj .obj/w2

# Phase A pointer slots (same build prerequisites; sanitizes the real callers):
python3 tests/wide-model/pointer-slots.py --obj .obj/w2
python3 tests/wide-model/pointer-slots.py --obj .obj/w2 --sanitize --workdir .obj/pointer-slots/sanitized

# Phase A checked operand fetch (interpreter library built first):
python3 tests/wide-model/text-fetch.py --obj .obj/w2
python3 tests/wide-model/text-fetch.py --obj .obj/w2 --sanitize --workdir .obj/text-fetch/san
python3 tests/wide-model/text-extent.py --em-int .obj/w2/staging/lib/ack/em_int \
  --baseline .obj/w2/em_int-before-textfetch   # save the pre-change binary first

# Phase B precursor: call/return frame checks and the RED direct-call fixture
python3 tests/wide-model/call-frame.py --obj .obj/w2 --mutate
python3 tests/wide-model/call-frame.py --obj .obj/w2 --sanitize --mutate \
  --workdir .obj/call-frame/san
python3 tests/wide-model/call-tracer.py --staging .obj/w2/staging
python3 tests/wide-model/call-tracer.py --staging .obj/w2/staging --wide-expect 255

# Phase C: bounded shared startup; --em-int can select a baseline or ASan build
python3 tests/wide-model/startup-argv.py --staging .obj/w2/staging
python3 tests/wide-model/startup-c-argv.py --staging .obj/w2/staging
python3 tests/wide-model/procedure-order.py --staging .obj/w2/staging
python3 tests/wide-model/startup-exit.py --staging .obj/w2/staging

# Phase A function-result transfer (interpreter library built first):
python3 tests/wide-model/fra-transfer.py --obj .obj/w2
python3 tests/wide-model/fra-transfer.py --obj .obj/w2 --sanitize \
  --workdir .obj/fra-transfer/san

# Phase A diagnostic pointer slots (interpreter library built first):
python3 tests/wide-model/diagnostic-slots.py --obj .obj/w2
python3 tests/wide-model/diagnostic-slots.py --obj .obj/w2 --sanitize \
  --baseline-source --workdir .obj/diagnostic-slots/san
python3 tests/wide-model/diagnostic-slots.py --obj .obj/w2 \
  --baseline .obj/diagnostic-slots/base/em_int   # save the pre-change binary first

# Phase A real calls, results and handled traps (staged tools built first):
python3 tests/wide-model/rtt-result.py --staging .obj/w2/staging \
  --baseline .obj/fra-transfer/base/em_int   # save the pre-change binary first
python3 tests/wide-model/rtt-result.py --staging .obj/w2/staging \
  --interpreter .obj/fra-transfer/em_int-sanitized
```

`run.py` exits 77 when the staged `ack`/`em_int` are absent, so a CI step can
skip cheaply. `--staging` defaults to `.obj/nat/staging`.

## Why the slice avoids some 64-bit operations

Measured on this branch base (`efb40a6bd`, `NOTES-WIDE.md` M1-5), the EM44
runtime implements these 8-byte operations: constants (`ldc`), loads and
stores (`loi`/`sti`/`sdl`/`ldl` 8), add/sub/negate, and/cm, compare,
`slu`/`sru`/`sri`. It does **not** implement:

| Operation | Where it refuses | Symptom |
| --- | --- | --- |
| `MLI 8`, `DVI 8`, `RMI 8` | `util/int/do_intar.c` via `arg_wi` (`util/int/text.h:94`) | trap `Illegal odd or zero argument` |
| `SLI 8` (signed left shift) | `util/int/do_intar.c:122-130`, `arg_wi` | trap `Illegal odd or zero argument` |
| `CII` with an 8-byte operand | `util/int/do_conv.c:22-62` (cases 1/2/4 only) | trap `Illegal instruction` |
| `printf("%lld")` | em44 `libc`, no `ll` length modifier | prints `ld` |

So the slice never divides or multiplies a 64-bit value, never narrows one
with a cast, uses `unsigned long long` for shifts, and prints its 64-bit
hash byte by byte. Widening any of those gaps is W64-1 work, tracked
separately in `PLAN.md` P0-5.
