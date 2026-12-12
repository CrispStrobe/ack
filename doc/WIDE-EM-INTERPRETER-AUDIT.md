# W2 interpreter architecture audit

Audited `187b57942546d4096e0fa307647ca1ef49129e5c`. This is a W2 design and
acceptance record, not a claim of production 4/8 execution.

**Decision: converge at checked memory/stack access and the existing opcode and
call engine.** Keep `wide.c` frozen as a bounded fixture runner until the shared
vertical slice below passes. Keep loadfile validation separate from execution;
reuse the bounded reader where useful, not its dispatch loop or operand stack.
Do not lift the pointer-size gate in `read.c` or funnel 4/8 into today's legacy
handlers. Sharing the eventual production path is practical in stages: the
existing frame layout already derives from `wsize`/`psize`, but memory, operand
fetch and result transfers must be safe *before* that frame machinery sees 4/8.

| Option | Verdict |
| --- | --- |
| Extend `wide.c` with its own calls, frames and arithmetic | No. It would duplicate AB/LB, RSB, FRA, trap, startup and decoder semantics. The current upward byte stack has no guest frame addresses or shadow state. |
| Widen `ptr`/`long` and admit 4/8 in `rd_header` | No. It leaves four two-or-four-byte decoders, signed host-long pointer stores, unbounded access and width-dependent control records. LP64 success alone would not fix it. |
| Factor a byte codec alone | A valid first patch **with a checked caller on each side**. Raw `uint64_t` codec loops already exist in `wide.c`; merely relocating them would not de-risk calls. Plugging the codec into `memdirect.h` first would preserve unchecked accesses and biased stack pointers; replacing store loops wholesale would change when write-protection and shadow updates happen. No isolated production edit in this audit. |
| Share checked access, then reuse `DoCases`, `do_ptrar.c`, `call`/`poprsb` and FRA | Recommended. Preserve existing narrow layout and public behaviour. Keep mode policy (loadfile bounds, supported opcode forms/features, separate flags for diagnostics/caps) at the edges, not branches in independent instruction implementations. |

## Width and control-state inventory

Source references below are to `util/int/` unless specified otherwise. Counts
are for these named sites, not an exhaustive interpreter porting estimate.

| Boundary | Observed at the audited revision | Consequence |
| --- | --- | --- |
| On disk vs in memory | `doc/WIDE-EM-SPEC.md` §§3–4: eight-byte LE loadfile records, distinct from ACK objects (`uint32_t` image/section/symbol fields); loadfiles have separate logical and serialized `UINT32_MAX` byte caps, and signed-32 symbolic global immediates. `util/ass/ass00.h` declares `cons_t` as `long`; `assci.c:481–490` gates `--wide` on 64-bit `long` and at least 32-bit `int`. `wide.c:152–186` checks eight-byte header words before converting to `size_t`, caps text/data at 1 MiB each, and accepts one zero-local procedure at offset zero. | Keep container offsets, runtime slot bits, and host allocation lengths distinct. Do not cast a raw slot/header word to `size_t`, `long`, or a host pointer before validation. The interpreter can use `uint64_t` even on LLP64/ILP32; that does not make `em_ass --wide` portable to those hosts. |
| Host-long and pointer-width branches | `global.h:17–34`: `ptr` = `unsigned long`, `size` = `long`. Three `psize == 2` branches in `init.c:77–79` choose address cap and signed offset bounds; `ML` for existing 2/2, 2/4, 4/4 is respectively `65533`, `2147483645`, `2147483643` per the formula. Four `psize == 2` macros in `memdirect.h:13–31` decode stack, data, text and FRA slots as two bytes or four; the text macro has no current caller. Four pointer stores (`dt_stdp/dt_stip`, `st_stdp/st_stip`) cast the input to signed `long` then shift. `read.c:84–116,317–327` admits 2/2, 2/4, 4/4, reads all eight part-2 fields via a signed-`long` accumulator. | Separate pointer bits (`uint64_t`), signed arithmetic operand (`int64_t` or explicit signed-magnitude from raw bits), validated host indexes (`size_t`), PI indices and signed legacy PI sentinel. Keep narrow caps and signed immediate limits; do not obtain a 64-bit stack by just raising `ML`. Audit `p2i`/`i2p`, logging and `%lu`, and hostio/dump boundaries before changing a typedef. |
| Global/stack windows | `mem.h:12–16,38–72`: data range uses `a+n<=HP` (exclusive HP); stack uses `SP<=a && a+n-1<=ML` (inclusive ML); both add unchecked values. Four live range predicates there add lengths (`is_in_data`, `is_in_stack`, `w_is_in_stack`, `is_in_FRA`). `stack.c:38–52,98–109` forms `stack + ML` (and shadow equivalent) outside host allocation before subtracting guest addresses. `newHP`/`newSP`/`incSP`/`decSP` manage allocations and space collision; `newHP` only tests the *active* stack range, not all values above the stack. `wide.c:191–205` already uses subtraction-based data extent checks and a separate guarded BE operand reader. | Validate `[addr,addr+n)` using ordered subtraction and actual extent, with an explicit zero-size policy. For stack use a real host offset `ML - addr` after validation; the next guest byte is at host index minus one. Bound allocations and register motion before add/subtract; do not dereference pointer bits just because a slot decoded successfully. Code and data resolution are separate. |
| Pointer opcodes and text | `do_ptrar.c:36–91`: `ADP` uses signed `arg_f`; `ADS` pops signed 2/4 via `arg_wi` and clips to `arg_f`; `SBS` converts unsigned pointer subtraction to `long`, conditionally checks only the 2-byte overflow case and pushes the requested result width. `do_comp.c:95–105` compares unsigned pointers. `text.h:20–59,65–95` has unchecked 1/2/4-byte fetches, signed shifts, `arg_p` checks only the upper bound, and `arg_wi` rejects 8. `switch.c` uses generated `DoCases` from `etc/ip_spec.t`; `newPC` checks the starting PC, not the entire operand. `LDE`/`LDL` are *double-word copies*, not generally pointer loads (`do_load.c:145–161`). | Decode text with checked BE fetch and explicit sign extension, before side effects; validate procedure targets and operand extent within the active procedure. Allow 8 only at explicit `ADS`/`SBS`/other qualified consumers, not by loosening `arg_wi` globally. ACK's ANSI frontend chooses a pointer-width integer (`lang/cem/cemcom.ansi/main.c:227–240`), so 4/8 needs `ADS 8` and `SBS 8`, not just `ADP` or word adds. |
| Guest startup | `main.c:209–217,307–338`: wide fast path returns before legacy startup/options; default path passes image name as guest `argv[0]`, then calls `ENTRY` with `RSB_STP`. `init.c:81–149` appends two null-terminated pointer vectors and word-aligned strings to global data, then pushes envp, argv, argc in that order. Entry `AB` offsets are `0,w,w+p`, total `w+2p` bytes: 4/8 is `0,4,12`, total 20. `lang/cem/libcc.ansi/head_ac.e:28–53` consumes those exact offsets, forwards to `main` and calls `exit`. | Do not assume p-aligned pointer args or substitute the host argv pointers. Budget vector lengths, strings, GDA+heap growth and stack before writing. A fixture `_m_a_i_n` returning directly is not C startup or monitor qualification. |
| Pointer cells and save/restore | `mem.h:16` maps negative offsets to LB, nonnegative to AB; `dppop/dppush` in `stack.c` remove/reserve `psize`, with word (not pointer) alignment. `call` (`do_proc.c:64–78`) saves caller SP as the new AB, pushes the RSB, sets PI and PC, reserves locals and invalidates FRA. `rsb.c:28–62,83–106` lays out `code,PI,PC,LB,LIN,FIL` at ascending addresses and restores caller state; `segment.c` separately tracks AB for fragment checks. `newLB` sets `AB=LB+rsbsize`. `fra.c:23–55` copies guest bytes and shadow in both directions. Legacy `FRALIMIT=8` but `rd_header` requires `2*p` (16 for 4/8); `DoCAI` pops a signed host-long PI, `DoLPI` pushes a PI (not a text address). | Preserve byte packing, local/parameter bases, shadow/protection and operand order. A normal return restores caller state and SP to its argument base, then caller `ASP` removes args; `LFR` consumes the separate result. Validate `RET` result availability before reading. Direct nested calls first; separately gate `CAI`/`LPI`, lexical links (`LXL/LXA`, static link at AB), `LPB`, nonlocal `GTO`, `RTT`, and debugger/budget/host services. Type-5 text relocations are not PI values. |

The RSB offsets and sizes from `init_rsb()` (LIN is fixed at four bytes):

| Model | code | PI | PC | LB | LIN | FIL | bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2/2 | 0 | 2 | 4 | 6 | 8 | 12 | 14 |
| 2/4 | 0 | 2 | 6 | 10 | 14 | 18 | 22 |
| 4/4 | 0 | 4 | 8 | 12 | 16 | 20 | 24 |
| 4/8 | 0 | 4 | 12 | 20 | 28 | 32 | 40 |

`poprsb` treats `RSB_STP` differently from a normal `RSB_CAL`: it does not
restore the saved entry sentinel PI. Keep the two exits distinct. Existing
`DoRET` takes `FRA[sz-1]` for the initial word result, while `wide.c` takes
the low byte; do not silently change narrow (`main.c:438` consumes ES).
The shared 4/8 entry convention must retain the bounded runner's observed
low-byte result for its existing fixtures; a C library exit is a separate gate.

## Phased work and stop gates

| Phase | Produces | Starts after | Done when |
| --- | --- | --- | --- |
| A: checked access on the narrow engine | Split address-to-host mapping from slot codec and tags. Replace the biased stack and shadow bases; keep real `stack + index` backing for both. Port pointer loads/stores and RSB/FRA copies through checked spans without changing layouts or shadow/protection. Introduce checked BE fetch for generated interpreter dispatch. | This audit | Test-first codec and range controls below, then native 2/2, 2/4, 4/4 nested-call differential plus the existing gates. Do not enable 4/8 here. |
| B: direct call and arithmetic tracer | Feed validated 4/8 loadfile segments/table to shared dispatch, shared `ADP`/`ADS`/`SBS` and `CAL`/`RET`/`LFR`; retain a bounded per-mode opcode allowlist, segment/stack/dispatch budget and frame depth. Use a capped stack backing located above `UINT32_MAX` in **guest** address space for the gate, without allocating >4 GiB of host memory. | A green | Exact fixture and controls below pass on shared path, with all existing narrow/wide gates green. Keep options/entry features not proved by B explicitly refused. Do not duplicate these operations in `wide.c`. |
| C: production startup/runtime | Lay out guest argc/argv/envp using the same checked access; qualify the real C startup, then indirect/lexical control and host services in separate slices. | B green | `argc=3` with deliberately different args (includes the image name), an image-only invocation, argv/envp terminators, empty and nonempty env, word-aligned pointer at AB+4, and exact exit/stdout on real startup; then separately prove PI range checks, trap/return, nonlocal frame unwind and monitor I/O. Nothing here changes the object limits or qualifies another target. |

**Phase A, exact primitive contract.** Use byte spans and 2/4/8-byte LE bit
values with an explicit eight-bit byte requirement (`CHAR_BIT == 8`). No
typed loads, alignment assumptions, signed shifts or unvalidated
pointer formation; a span in increasing guest addresses may run backward
in the host stack. Check the available host bytes first and decide narrowing
at the caller (serialization rejects out-of-range fields; a width-specific
arithmetic result uses its specified truncation/overflow rule). Fixtures must
check each direction against independent literal bytes, with separate read
and write controls (`0xFEDCBA9876543210`, top-bit-set narrow values, p=8 slot
at offset 4, surrounding sentinels). Compare positive and negative strides,
full-width vs low-half load/writes, wrong byte order, width 0/3/9, short span
and passing the last *full* slot. Mutate range checking to add the length
first: `UINT64_MAX-3` and width 8 must fail without forming a host pointer,
not just be rejected by alignment. Exercise stack/shadow checks, not a codec
round-trip alone. Compare observable narrow exits and diagnostics against the
unaltered interpreter. ASan on bounded inputs and a 32-bit-`long` interpreter
build are part of the production portability gate, not verified by LP64.

**Phase B, exact call witness.** Save the current `em_int` as RED. Assemble
this readable fixture with `em_encode` then `em_ass --wide`; independently
parse the procedure table and check `(locals, PC)` = `[(4,0),(8,16),(0,34)]`
and entry index 0 for `_m_a_i_n`. The current bounded runner
must refuse the multi-procedure image. Shared execution must return **255**
with empty stdout/stderr. The two raw pointer bit patterns differ only in
bit 32 and are never dereferenced. The second actual pointer is a real
caller local, dereferenced from two frames down. Relay saves/reloads all
8 bytes of the pointer result, and both caller cleanups are 24 bytes. The
last tag follows a pointer starting at offset 12, not offset 16.

```em
 mes 2,4,8
.3
 con 8589934576U8
.4
 con 4294967280U8
 exp $_m_a_i_n
 pro $_m_a_i_n,4
 loc 5
 stl -4
 lde .4
 loc 19
 lal -4
 loc 7
 lde .3
 cal $relay
 asp 24
 lfr 8
 cmp
 ret 4
 end 4
 pro $relay,8
 lol 20
 ldl 12
 lol 8
 ldl 0
 cal $leaf
 asp 24
 lfr 8
 sdl -8
 ldl -8
 ret 8
 end 8
 pro $leaf,0
 lol 8
 loc 7
 bne *1
 lol 20
 loc 19
 bne *1
 ldl 12
 loi 4
 loc 5
 bne *1
 ldl 0
 ret 8
1
 lde .4
 ret 8
 end 0
```

`CAL`/branch operand fetches must stay within the caller procedure. The
callee must branch to its failure arm if either tag changes (expect status
0 and no output), and the upper-half-cleared `.3` control must also return
0. A wrong pointer slot width, return width, caller cleanup, p-aligned
arguments, changed saved LB/PC, or unchecked write to an RSB must fail the
layout/result/diagnostic checks. Unit/instruction controls must also:

- For the shared pointer-add kernel, sign-extend the specified operand
  width, then use unsigned slot-width arithmetic (modulo `2^(8*p)`); keep
  legacy null/segment diagnostics and do access validation separately.
  Test `ADP -4`, `ADS 4`, and both signs of `ADS 8`. In a raw bit-value
  oracle, `0x00000001fffffff0 + 0x0000000100000020 = 0x0000000300000010`;
  `0x0000000200000004 + (-8) = 0x00000001fffffffc`; `UINT64_MAX + 1`
  wraps to zero. Use a mapped same-fragment address in the EM integration
  (including a stack pointer above 4 GiB), not a dereference of the raw
  bit-pattern test. For `SBS`, compute sign and magnitude from the ordered
  operands before encoding the signed `s-t` result. Check both +12 and
  -12 as full 8-byte patterns, stack effect, and the signed result-width
  limits. Preserve the old narrow `FB_TEST`/ignore behaviour; deterministically
  reject an unrepresentable result in the checked 4/8 tracer rather than
  relying on host signed conversions. Use width-truncated, missing sign
  extension and reversed-subtraction mutations.
- Refuse an invalid/negative PI, a procedure entry at or beyond NTEXT, an
  entry not at a decoded instruction boundary, an immediate crossing its
  procedure end, high-bit record fields resembling valid low values,
  oversized or non-word-aligned locals, stack or frame-budget exhaustion,
  `RET` greater than the available result bytes, a store into protected
  frame metadata, and dereference into the unmapped gap or outside allocation.
  Assert the specific diagnostic and no host signal/sanitizer failure. A tight
  loop or recursive variant must hit the configured budget, not hang.
- Run the same nested control shape for 2/2, 2/4, 4/4 with `P=W` single-word
  moves or `P=2W` double-word moves, independent narrow constants and ABI
  offsets `(0,P,P+W,2P+W)`, preserving the current narrow binary/result.
  Re-run `spec-check.py`, `object-link.py`, `loadfile.py --baseline-ass`,
  `interpreter.py`, `run.py`, `test-em-int-budget.py` and
  `test-em-int-lines.py` on the same interpreter build where applicable.

**Stop:** if B requires a second implementation of argument packing,
return/control records or opcode semantics, stop at A and revisit the checked
memory/dispatch boundary. No W3 work, general 4/8 opt-in, new wire encodings or
host/guest ABI qualification is implied by this gate.

## Local baseline receipts (no interpreter or assembler changes)

- The staged `em_encode` → `em_ass --wide` assembled the witness. Independent
  decode: `(w,p,NTEXT,NDATA,NPROC,ENTRY,NLINE,SZDATA)` =
  `(4,8,60,3,3,0,0,28)` and procedure table `[(4,0),(8,16),(0,34)]`.
  Staged `em_int --wide` returned 1, empty stdout, and `EM44W: requires one
  entry procedure and no line table`. There is no 4/8 GREEN yet.
- The three narrow adaptations of that witness ran on staged `em_int -n500`:
  status 255 each; changing either tag or making the two comparison constants
  equal returned 0 each (12 runs, empty stdout/stderr). The narrow comparison
  constants were 4096 and 4095 in each target's pointer width. For `P=W`, use
  `LOE`/`LOL`/`STL` in place of `LDE`/`LDL`/`SDL`; use word size for the
  entry's local and return, and pointer size for the relay local and the
  callee results. The argument cleanup is `2*(W+P)`.
- Native staging at `.obj/w2/staging`: specification check, object-link
  (15 tests), emission (including pre-change `--baseline-ass` narrow
  comparison and 18 invalid cases), bounded 4/8 interpreter, narrow C slice
  (including its wrong oracle), budget (31/31) and line stops (41/41) passed.
  This reran existing staged tools; no rebuild, CI, host-port or sanitizer
  qualification was performed for this docs-only change.

## Phase A, first increment: checked narrow stack and shadow backing

Implemented on `feat/em44w-w2-objects` on top of `8cf9556ea` (local commit only;
no 4/8 path, no reader change, no opcode widening). The narrow layouts, the
public register semantics and every diagnostic string are unchanged.

**What changed.** `stackML`/`stackML_sh` are gone. `util/int/stackmap.h`
defines the one mapping used by both data and shadow bytes:

- `st_stack_span(a, n)` is `a >= SP`, `a <= ML`, `n-1 <= ML-a` for `n > 0`
  (and the same empty-span policy as before at the exclusive top `ML+1`);
- `st_stack_index(a)` is the host offset `ML - a`, formed as an integer
  subtraction and only after the span has been accepted;
- `stack_loc(a)` is `stack[st_stack_index(a)]`, `st_sh(a)` is
  `stack_sh[st_stack_index(a)]`.

`is_in_stack`, `w_is_in_stack`, `is_in_data` and `is_in_FRA` now use ordered
subtraction, so `UINT64_MAX-3` with length 8 is rejected instead of wrapping
to a small "valid" length. `init_stack` and `newSP` allocate and realloc the
real array and never form `stack + ML`; `st_clear_area` clears the shadow area
through indexes. `mem.h` requires `CHAR_BIT == 8`.

**Remaining unchecked callsites (recorded, not changed).** Every stack byte
now maps through a real offset, but a few callers still rely on the extent
they derived elsewhere rather than checking the bytes they touch:

| Site | Extent relied on |
| --- | --- |
| `do_logic.c` `DoAND`/`DoIOR`/`DoXOR`/`DoCOM` | operand length from `arg_w`; no `ch_in_stack(SP, 2*l)` |
| `do_comp.c`, `do_sets.c` byte loops | same, after `arg_w`/`arg_s` |
| `fra.c` `pushFRA`/`popFRA` | `st_inc(max(sz,wsize))` validates the new `SP`, not `SP+sz-1` explicitly |
| `moncalls.c` read/write loops | `is_in_mem(a, n)` for the whole span, then per-byte `in_stack` |
| `data.c`/`memdirect.h` data decode | `data_loc`/`dt_*` assume `ch_in_data` was called; pointer loads still shift signed `char` values (pre-existing UBSan, see below) |
| `text.h` text fetch | every operand is checked against the active fragment (see the checked-fetch increment below); the disassembler keeps its own unchecked reader |
| `dump.c` `std_*` | `in_stack`/`is_in_stack` per item; RSB field offsets are structurally inside the frame |

**Test-first artifact.** `tests/wide-model/stack-backing.c` links the real
`util/int` library and, for 2/2, 2/4 and 4/4, compares bytes and shadow bytes
with independent literal oracles at the last backed guest byte, the last full
pointer slot, a slot reached after growth past the initial allocation, and
after protection changes; it checks the empty span, one past the top, a
wrapping `UINT64_MAX` span, `is_in_data` bounds and that a checked load whose
span wraps traps (`EMEMFLT`, exit 1) instead of dereferencing.
`tests/wide-model/stack-bounds.py` builds it, runs it, then rebuilds
`stack.c` with the old `a + n - 1 <= ML` rule as a mutation control: the
selftest must fail `span/addition-overflow` and the probe must die on the
dereference (SIGSEGV/BUS, or an ASan report under `--sanitize`).

Receipts on this tree (baseline `8cf9556ea`, candidate `util/int` working
tree; interpreter `9f0d7080…` sha256, pre-change `1c19ff2c…`):

```
python3 tests/wide-model/stack-bounds.py --obj .obj/w2
  build/fixed, fixed/selftest, fixed/refuse-traps, mutation/selftest-goes-red,
  mutation/refuse-dereferences           5/5 PASS
python3 tests/wide-model/stack-bounds.py --obj .obj/w2 --sanitize --workdir .obj/phase-a/san
  as above; mutation probe reports AddressSanitizer BUS on a high address  5/5 PASS
python3 scripts/test-em-int-budget.py --staging .obj/w2/staging ...   31/31
python3 scripts/test-em-int-lines.py  --staging .obj/w2/staging ...   41/41
python3 tests/wide-model/spec-check.py                                PASS
python3 tests/wide-model/loadfile.py --em-ass .obj/w2/staging/lib/ack/em_ass
  --em-int .obj/w2/staging/lib/ack/em_int --baseline-ass .obj/w2/loadfile-base/em_ass
  8/8 PASS (incl. 2/2, 2/4, 4/4 byte-identical narrow execution)
python3 tests/wide-model/interpreter.py ...                           4/4 PASS
python3 tests/wide-model/run.py --staging .obj/w2/staging             PASS
python3 tests/wide-model/object-link.py --led .obj/w2/util/led/+led/led ...  15/15 OK
```

Narrow differential against the pre-change binary (same images, `argv[0]`
fixed so the diagnostic prefix is identical): nine cases — hello, recursion
with locals, 40 KB locals (the growth path), heap, divide-by-zero trap,
nested Pascal, `-d` disassembly, `-s64` stack-limit trap, and `LOG=1` (the
18 MB log, including `std_all` stack and RSB dumps) — all identical stdout,
stderr and status; the log files are byte-identical. Source-level diff:
`em_int` output plus `.obj/phase-a/narrow-differential.json` in the scratch
tree; the script is intentionally not committed because it needs a pre-change
binary built from `8cf9556ea`.

ASan/UBSan of the whole interpreter (`util/int/*.c` + `host/main.c`,
`-fsanitize=address,undefined`, non-sanitized em_data/em_hostio) over the six
program cases: no AddressSanitizer report, and the UBSan message multiset is
identical to a sanitized build of `8cf9556ea` — the remaining reports are the
pre-existing `left shift of negative value` in `memdirect.h`/`text.h`
decoding, which this increment deliberately does not touch.

**Unverified here.** A 32-bit-`long` interpreter build (no 32-bit runtime on
this arm64 host); the wide runner, `read.c`, `wide.c` and all 4/8 behavior
(unchanged and still frozen); the full debug-dump categories beyond `LOG=1`
on one C program; the other stack-heavy byte loops above; Windows. Note also
that `ab` does not track header dependencies for these objects: after editing
`util/int/*.h`, `touch util/int/*.h` before rebuilding or some objects keep
the old mapping.

## Phase A, second increment: bounded pointer slots on stack and data

`util/int/ptrslot.h` encodes and decodes unsigned 2/4/8-byte LE bits. It
takes an array extent, the low-byte index, and a host stride of +1 or -1;
it checks the entire span before indexing. The narrow stack and data
`st_*dp`, `st_*ip`, `dt_*dp`, and `dt_*ip` pointer loads and stores now use
it. Loads still check the guest range, word alignment and shadow before
decoding. Stores stage the low `psize` bytes, then check protection, write
the byte, and update its tag in increasing guest-address order. This
keeps the legacy truncation, warnings and public `ptr` ABI. Neither the
loadfile width gate nor `wide.c` changed: 8-byte slots are qualified only
at the primitive level.

`tests/wide-model/pointer-slots.py` compiles the witness and the actual
`stack.c`/`data.c` callers. The same gate initially failed to compile on
`f07bd8e15` because `ptrslot.h` did not exist. Its four runtime mutations
then proved that wrong byte order and low-half-only results independently
fail each literal byte oracle. Tests cover the 8-byte slot at offset 4,
narrow top-bit-set values, both strides, rejected spans and unchanged
outputs, 2/4 word-aligned but not pointer-aligned slots, all three narrow
layouts, and interior per-byte protection warnings and tags.

**Local receipts** (macOS arm64, no 32-bit-`long` build):

```sh
# Save the pre-change interpreter before edits (f07bd8e15):
mkdir -p .obj/pointer-slots/base
touch util/int/*.h
ninja -f .obj/w2/build.ninja -j4 +em-interpreter
cp .obj/w2/staging/lib/ack/em_int .obj/pointer-slots/base/em_int

# Regenerate the graph for the new globbed header and force a full rebuild:
touch util/int/build.py util/int/*.h
TMPDIR="$PWD/.obj/w2/tmp" PYTHONPATH="$PWD/../ack/.obj/python-deps" \
  gmake OBJ=.obj/w2 PREFIX="$PWD/.obj/w2/staging" LUA=lua \
  NINJA='ninja -j4' AB_SANDBOX=no +em-interpreter
# Verify the header alone causes stack.c/data.c to rebuild, then relink/export:
touch util/int/ptrslot.h
ninja -f .obj/w2/build.ninja -j4 +em-interpreter

python3 tests/wide-model/pointer-slots.py --obj .obj/w2
python3 tests/wide-model/pointer-slots.py --obj .obj/w2 --sanitize --workdir .obj/pointer-slots/sanitized
python3 tests/wide-model/stack-bounds.py --obj .obj/w2 --workdir .obj/pointer-slots/stack-bounds
python3 tests/wide-model/spec-check.py
python3 tests/wide-model/loadfile.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int --baseline-ass .obj/w2/loadfile-base/em_ass
python3 tests/wide-model/interpreter.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int
python3 tests/wide-model/object-link.py --led .obj/w2/util/led/+led/led \
  --ashow .obj/w2/util/amisc/+ashow/ashow --aout2bin .obj/w2/util/amisc/+aout2bin/aout2bin
python3 tests/wide-model/run.py --staging .obj/w2/staging --output .obj/pointer-slots/narrow-c.json
python3 scripts/test-em-int-budget.py --staging .obj/w2/staging --output .obj/pointer-slots/budget
python3 scripts/test-em-int-lines.py --staging .obj/w2/staging --output .obj/pointer-slots/lines
python3 .obj/pointer-slots/nested-diff.py
python3 .obj/pointer-slots/native-diff.py

# Whole-interpreter sanitizer check of the bounded wide gate:
obj=.obj/w2
cc -g -O1 -fsanitize=address,undefined -fno-sanitize-recover=all \
  -DUNREACHABLE_CODE='__builtin_unreachable()' -DNORETURN=_Noreturn \
  -Iutil/int -I"$obj/h/+h_hdr" -I"$obj/modules/src/em_data/+em_data_hdr" \
  -I"$obj/modules/src/em_hostio/+em_hostio_hdr" -I"$obj/util/int/+DoCases" \
  -I"$obj/util/int/+PrCases" -I"$obj/util/int/+warn_h" \
  -I"$obj/util/int/+warn_msg" -I"$obj/util/int/+trap_msg" \
  util/int/*.c util/int/host/main.c "$obj/modules/src/em_data/+em_data_lib/em_data.a" \
  "$obj/modules/src/em_hostio/+em_hostio_lib/em_hostio.a" -lm -o .obj/pointer-slots/em_int-sanitized
ASAN_OPTIONS=detect_leaks=0 python3 tests/wide-model/interpreter.py \
  --em-ass .obj/w2/staging/lib/ack/em_ass --em-int .obj/pointer-slots/em_int-sanitized
```

Pointer-slot gate 9/9 both native and ASan/UBSan (including the callers),
stack backing 5/5, specification pass, loadfile 8/8, bounded wide 4/4
(also 4/4 with the whole interpreter built under ASan/UBSan), object
15/15, narrow C slice pass, budget 31/31, line stops 41/41. The local
nested-call differential checked 2/2, 2/4 and 4/4 with a word tag followed
by a pointer to a live caller local, relayed to a leaf; exits 42 or 0
for the wrong tag, with identical empty stdout/stderr on both builds (6/6).
The separate EM44 differential matched 9/9, including the trap diagnostic,
disassembly and `LOG=1` stack dump. Staged `em_int` SHA-256: baseline
`a6a727811e3787fbdfe60b54e8f71c7ae05896fbcb83f0b0867a1b7c4b1c57af`,
candidate `e00f367cadf08672d7448d7c03c0134f43835f682a1a063f7db56b1b3a15446a`.

**Still open in Phase A.** `dump.c` still uses direct stack/data/FRA
pointer macros; `p_in_text` is unused and separate from BE instruction
operands. The remaining stack/shadow byte loops in the table above
(`do_logic.c`, `do_comp.c`, `do_sets.c`, `moncalls.c`, the data decode) are
unchanged. Repeat the narrow differential after those changes and build with
32-bit `long` before claiming host portability. The focused sanitizer pass
does not qualify all legacy signed integer decoding or the other unchecked
sites.

## Phase A, next increment: checked BE operand fetch

Implemented on `feat/em44w-w2-objects` on top of `a6112dea7` (local commit
only; no 4/8 admission, no decoder wide form, no change to `arg_wi` or any
other width gate, `wide.c` untouched). Normal programs, disassembly,
budget counting, line stops and trap messages are unchanged apart from the
debug instruction counter described below.

**What changed.** `util/int/textfetch.h` is the one operand decoder:

- `tf_be_bits(at, n)` assembles 1, 2 or 4 bytes from unsigned `char` values
  into an `unsigned long`; there is no typed load and no alignment
  assumption.
- `tf_sign_extend(bits, n)` takes the sign from bit `n*8-1` of the assembled
  value and subtracts `2^(n*8)` in `int64_t`, so it never shifts a negative
  value, never relies on `char` signedness and never converts an
  out-of-range value to a signed type. `0x8000`/`0x80000000` decode to
  `-32768`/`-2147483648`, `0xffff`/`0xffffffff` to `-1`, on LP64 and ILP32.
- `tf_arg_s`, `tf_arg_u`, `tf_shortie` and `nextPCbyte_checked` are the only
  readers; each checks its span first, then advances `PC` by the width. The
  shortie form computes `high * 256 + low` instead of shifting a negative
  `high`, which was undefined behaviour for the `loc sN`/`bra sN` forms.
- `tf_span_ok(at, n)` is `n > 0 && at >= tf_ep && at <= tf_ff && n <= tf_ff - at`:
  ordered subtraction, no `at + n` before validation.
- `tf_ep`/`tf_ff` are the active fragment's extent, refreshed by `newPC()`,
  which is the only routine that gives `PC` a value. A fetch therefore
  costs three compares and two loads, not a procedure-table walk, and a
  fetch before any `newPC()` (both zero) is refused.

`text.h` keeps every macro name the generated `DoCases` uses, but `L/P/N/
U_arg_2/4` and `S_arg` now expand to those helpers, so all 471 generated
case labels are checked without touching `mkiswitch`. `switch.c` reads the
secondary/tertiary escape byte with `nextPCbyte_checked`; the main loop's
`nextPCbyte()` is unchanged and remains valid because `newPC(PC)` has just
admitted `PC`. The disassembler keeps its own unchecked `Lt/Pt/Nt/Ut_arg`
reader and `TC` (comment in `disassemble.c`): it walks all of `[0,DB)`, has
no active procedure to bound an operand, and reports a bad opcode and
continues instead of trapping. Decoder and debugger rules are separate on
purpose.

**Boundaries and fault precedence.** An operand may *end* at `pr_ff` or at
`DB` — the last instruction of a fragment may finish exactly at its limit,
including the last fragment at the end of the text — but a fetch that would
cross either limit is refused *before* any byte is read or any handler runs.
The refusal is the trap the interpreter would otherwise take when `PC`
reached the first byte after the operand, using `newPC()`'s own precedence
(text limit before fragment limit): `wtrap(WPCOVFL, EBADPC)` when `end >= DB`,
otherwise `wtrap(WPCPROC, EBADPC)`. So a truncated image keeps the same
`EBADPC` trap, the same message, the same warning number (172 or 173) and the
same exit status 1; what changes is that the handler no longer executes its
side effects first and that `PC` still points at the operand, not past it.
`EBADPC` is not returnable, so no handler can observe the difference except
through the machine state the (non-returning) trap handler is given.

The one observable difference is the debug instruction counter in the
message (`INR = n`, compiled in by `logging.h`): the trap now happens in the
same instruction instead of the next one, so `INR` is one lower for a
fragment crossing. `tests/wide-model/text-extent.py` compares the full
diagnostic against the pre-change binary with `INR` normalized and records
that the rest is byte-identical.

**Fast path cost.** The opcode byte keeps one `newPC` check per instruction;
the operand check is inlined (no call per byte, no call for the common case —
only a refused span calls out-of-line `tf_span_fault`). A 10,000,000-iteration
C loop (`loc`/`add`/`bne`/`bra` mix, 2/4/4) ran in 2.867 s on the pre-change
binary and 2.884 s on the candidate (minimum of five runs each, ratio 1.006;
medians 2.868 s / 2.889 s). That is within about half a percent and is the
price of the check per operand, not per byte.

**Test-first artifacts.**

- `tests/wide-model/text-fetch.c` / `text-fetch.py` links the real library.
  `selftest` checks the span table at the first byte, the last byte, the last
  full 2- and 4-byte operand, the whole fragment, one past each limit, zero
  width, a `UINT64_MAX-3` span and `ULONG_MAX`, then decodes literal byte
  sequences (big-endian order for 2 and 4 bytes — the reversed value must not
  appear), both sign boundaries of 2 and 4 bytes, negative and positive
  shorties, the escape byte at the last byte of a fragment, and that every
  fetch advances `PC` by exactly its width. `trap <case>` refuses a fragment
  crossing (warning 173), a text crossing (172), a 4-byte text crossing
  (172), an escape byte starting at `pr_ff` (173) and a fetch before the
  fragment start (173), each with exit 1 and the exact
  `trap "Program counter out of range"` diagnostic. The driver's mutation
  control restores the unchecked fetch: the span assertions go red, the
  probe reaches the handler (`REACHED text`) and, with `--sanitize`,
  AddressSanitizer reports the read past the text allocation, while the
  fixed witness is clean under ASan/UBSan.
- `tests/wide-model/text-extent.py` builds loadfiles byte by byte (not with
  `em_ass`) so an instruction can sit exactly on a boundary: a normal
  program whose last operand (`ret 0`) ends at `DB`; the same shape in a
  procedure followed by another (`pr_ff < DB`); a two-byte `loc` at the last
  byte of the entry fragment whose operand runs into the next procedure; a
  two-byte `loc` at the last byte of the text; a bare `SECONDARY` opcode as
  the last byte; and big-endian/sign-extension exit-status cases
  (`loc 2 0x0102` exits 2, not 1; `loc 4 0x00000102` exits 2, not 0;
  `-3`/`-1`/`-2` shortie exit 253/255/254). All run for 2/2, 2/4 and 4/4.
  With `--baseline` every case except the escape-byte one must match the
  pre-change interpreter's status and diagnostic; the escape-byte case is
  excluded because the old path read past the text allocation (undefined
  outcome), while the checked build reports `EBADPC`/172 deterministically.

**Local receipts** (macOS arm64; no 32-bit-`long` build, no CI, no push):

```sh
mkdir -p .obj/w2/tmp .obj/w2/pylib
pip install --quiet --target .obj/w2/pylib libconf==2.0.1
# The copied .obj/w2/Makefile needs the rp2040 entry: its plat references
# mach/thumb/libem+lib_rp2040, which is only declared for a PLATS entry.
sed -i '' 's/^PLATS = em44$/PLATS = em44 rp2040/' .obj/w2/Makefile
TMPDIR=$PWD/.obj/w2/tmp PYTHONPATH=$PWD/.obj/w2/pylib \
  gmake -f .obj/w2/Makefile OBJ=.obj/w2 PREFIX=$PWD/.obj/w2/staging +em-interpreter

python3 tests/wide-model/text-fetch.py --obj .obj/w2
python3 tests/wide-model/text-fetch.py --obj .obj/w2 --sanitize \
  --workdir .obj/text-fetch/san
python3 tests/wide-model/text-extent.py --em-int .obj/w2/staging/lib/ack/em_int \
  --baseline .obj/w2/em_int-before-textfetch
python3 scripts/test-em-int-budget.py --staging .obj/w2/staging \
  --output .obj/int-budget-text
python3 scripts/test-em-int-lines.py --staging .obj/w2/staging \
  --output .obj/int-lines-text
python3 tests/wide-model/interpreter.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int
python3 tests/wide-model/stack-bounds.py --obj .obj/w2 --workdir .obj/text-fetch/stack
python3 tests/wide-model/pointer-slots.py --obj .obj/w2 --workdir .obj/text-fetch/ptrs
python3 tests/wide-model/spec-check.py
python3 tests/wide-model/loadfile.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int
# Differential against the pre-change binary (same .out, same argv[0]):
python3 .obj/text-fetch/native-diff.py     # 9/9
python3 .obj/text-fetch/nested-diff.py     # 6/6
```

Checked-fetch gate 10/10 native and 10/10 ASan/UBSan; hand-built image cases
57/57 (including 27 that also compare against the pre-change binary); budget 31/31; line stops
41/41; bounded wide interpreter 4/4; stack backing 5/5; pointer slots 9/9;
specification pass; loadfile 8/8. Narrow differential 9/9 against
`e00f367c…` (hello, deep recursion, large locals, heap, a caught divide
trap, deep Pascal, `-d` disassembly byte-identical, `-s64` stack limit and
`LOG=1` stack dump byte-identical), nested 2/2, 2/4, 4/4 6/6. `em_int` SHA-256
baseline `e00f367cadf08672d7448d7c03c0134f43835f682a1a063f7db56b1b3a15446a`,
candidate `ceb48339ca076671e0eef07a4d3476885b65efc5803596d247f772218345ba76`.

A whole-interpreter ASan/UBSan build (the command in the pointer-slot
receipt above) also ran the hand-built images: every boundary case passed,
including both crossings, but the nine cases whose exit status is negative
die in `stack.c:499` (`st_ldsw`'s `l = (l << 8) | ...` on a sign-extended
byte), a pre-existing UB in the word load that `mon` uses, not in the new
operand decode (`stack.c` is untouched here). `interpreter.py` on the same
sanitized build passes 4/4. This is the same legacy signed-shift class the
previous section records; it is not fixed in this increment.


**Deliberately not in this increment.** 8-byte operand forms (the decoder
assembles 1/2/4 only; 4/8 needs `ADS 8`/`SBS 8` consumers first), the
disassembler's reader, `arg_wi`/`arg_wn` width gates, `wide.c`, `dump.c`,
RSB/FRA copies and the remaining stack loops in the table above. The
procedure extent is cached by `newPC()`; any future code that assigns `PC`
directly would have to refresh it, which the comment in `textfetch.h` states.

## Phase A, third increment: checked function-result transfer (FRA copy and RSB extent)

Implemented on `feat/em44w-w2-objects` on top of `468d1cb7b` (local commit
only; no 4/8 admission, no reader change, no opcode or operand widening,
`wide.c` untouched). The narrow frame layouts, the `FRALimit` option, the
`max(sz, wsize)` stack motion, the `FRA[sz-1]` entry convention and the
`RSB_STP`/`RSB_CAL`/`RSB_RTT`/`RSB_NRT` exits are unchanged; every legal call
and return transfers exactly the bytes and shadow tags it did before.

**What changed.** Both directions of the function-result transfer are now
bounded before the first byte moves, and a local base has to leave its whole
Return Status Block inside the operand stack:

- `fra.c` `popFRA(sz)` refuses `sz > FRALimit` and a span that is not backed
  by the operand stack (`is_in_stack(SP, sz)`) with `EMEMFLT`. Both checks
  precede the copy, so a refusal leaves the area, the stack and `SP`
  untouched. Previously `sz` was copied blindly: `DoRTT` restores `FRASize`
  from the trap frame, which a guest can overwrite, so a trap handler could
  make the interpreter copy up to `2^(8*wsize)-1` bytes out of a stack that
  only backs a few, and into an area `Malloc`ed with exactly `FRALimit`
  bytes.
- `fra.c` `pushFRA(sz)` refuses `sz > FRALimit` (`EMEMFLT`) before the stack
  reservation; the destination span is reserved and validated by `st_inc()`
  itself, so only the area read needs a bound.
- `stack.c` `newLB(p)` now requires `is_in_stack(p, rsbsize)` in addition to
  the one-byte `in_stack(p)` it had. `AB = LB + rsbsize` is derived from the
  base, so a base whose block does not fit left `AB` outside the stack and
  every later local/parameter access in that frame resolved in the wrong
  region before trapping. The new test runs after `is_wordaligned` and
  `is_LB`, so `WLBODD`/`WLBRSB` precedence and every diagnostic a misaligned
  or RSB-less base produced are unchanged; only a base that used to be
  accepted is refused (`WLBOUT`, trap `ESTACK`, "Stack overflow").

These refusals are the `EMEMFLT`/`ESTACK` trap classes the surrounding
unchecked accesses would have taken anyway; what changes is that no host
index is formed and no byte is copied first. `poprsb` still reads each RSB
field through the checked `st_*` accessors and keeps its `RSB_STP` early
return (the saved entry sentinel PI is not restored) and its `RSB_CAL` path
unchanged, and `DoRET` still takes `FRA[sz-1]`.

**Test-first artifacts.**

- `tests/wide-model/fra-transfer.c` / `fra-transfer.py` build the witness
  against the real `fra.c` and `stack.c`. `selftest` compares both copies
  with independent literal bytes and per-byte shadow tags (2/2, 2/4, 4/4,
  and a 16-byte area), the `max(sz, wsize)` stack motion in both directions,
  the legacy "shadow undefined beyond `FRASize`" rule for `k = 0`, `1` and
  `sz`, sentinels immediately around the area and the reservation, a result
  that ends exactly at the last backed guest byte, a zero-size transfer at
  the empty stack, and the sizes the legacy word-aligned motion permits. Four
  probes run one refusal each and must end in the specific trap with no
  `REACHED` marker and no sanitizer report: `popFRA(FRALimit + wsize)`,
  `pushFRA(FRALimit + wsize)`, `popFRA(8)` with five backed bytes, and
  `newLB(ML-1)` in a 2/4 machine with an `RSBCODE` word planted there.
  Four mutations, one per check, must then reach the transfer or die in the
  sanitizer.
- `tests/wide-model/rtt-result.py` assembles real EM for 2/2, 2/4 and 4/4
  with the staged `em_encode`/`em_ass`: a caller local's address relayed
  through two frames and dereferenced by a leaf (tag 7 exits 42, tag 8 exits
  0 through `CAL`/`RET`/`LFR`), a `SIG`/`TRP` trap handled by a guest `RTT`
  that returns to the interrupted code and exits 33, and the same handler
  overwriting the trap frame's saved `FRASize` with all-ones before `RTT`.
  The last case must exit 1 with `trap "Addressing non existent memory"`, be
  reproducible on a second run, and `--baseline` must show that the
  pre-change interpreter did not refuse it.

**Local receipts** (macOS arm64, `.obj/w2`, staged tools; no 32-bit-`long`
build, no CI, no push). The pre-change interpreter was saved as
`.obj/fra-transfer/base/em_int`, SHA-256
`ceb48339ca076671e0eef07a4d3476885b65efc5803596d247f772218345ba76`; the
candidate is `8d8ea1f93701e7ddab240f355c235090795dd1bdcee655c49a2888fc5249d337`.

```sh
ninja -f .obj/w2/build.ninja -j4 +em-interpreter     # rebuilds fra.c, stack.c
python3 tests/wide-model/fra-transfer.py --obj .obj/w2           # 10/10
python3 tests/wide-model/fra-transfer.py --obj .obj/w2 --sanitize \
  --workdir .obj/fra-transfer/san                                # 10/10
python3 tests/wide-model/rtt-result.py --staging .obj/w2/staging \
  --baseline .obj/fra-transfer/base/em_int                       # 24/24
python3 tests/wide-model/rtt-result.py --staging .obj/w2/staging \
  --interpreter .obj/fra-transfer/em_int-sanitized               # 12/12
python3 tests/wide-model/stack-bounds.py --obj .obj/w2 --workdir .obj/fra-transfer/stack-bounds    # 5/5
python3 tests/wide-model/pointer-slots.py --obj .obj/w2 --workdir .obj/fra-transfer/ptr-slots      # 9/9
python3 tests/wide-model/text-fetch.py --obj .obj/w2 --workdir .obj/fra-transfer/text-fetch        # 10/10
python3 tests/wide-model/text-extent.py --em-int .obj/w2/staging/lib/ack/em_int \
  --baseline .obj/fra-transfer/base/em_int                       # 57/57 required
python3 tests/wide-model/spec-check.py                           # pass
python3 tests/wide-model/loadfile.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int \
  --baseline-ass .obj/w2/loadfile-base/em_ass                    # 8/8
python3 tests/wide-model/interpreter.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int                        # 4/4
python3 tests/wide-model/object-link.py --led .obj/w2/util/led/+led/led \
  --ashow .obj/w2/util/amisc/+ashow/ashow \
  --aout2bin .obj/w2/util/amisc/+aout2bin/aout2bin               # 15/15
python3 scripts/test-em-int-budget.py --staging .obj/w2/staging \
  --output .obj/fra-transfer/budget                              # 31/31
python3 scripts/test-em-int-lines.py --staging .obj/w2/staging \
  --output .obj/fra-transfer/lines                               # 41/41
python3 .obj/fra-transfer/diff/native-diff.py                    # 9/9
python3 .obj/fra-transfer/diff/nested-diff.py                    # 6/6
```

The four `fra-transfer` mutations are all red: removing the pop bound reaches
`REACHED popFRA(12)` natively and reports a heap-buffer-overflow under ASan;
removing the pop span check reaches the stack motion after reading past the
top (`trap "Stack overflow"` instead of `EMEMFLT`, and UBSan reports the
overflowing `ML - a` index); removing the push bound reaches
`REACHED pushFRA(12)` and overflows the area under ASan; restoring the
one-byte base check reaches `REACHED newLB accepted local base 2147483644`.

Runtime evidence (narrow, no 4/8): the pre-change interpreter on
`rtt-huge-22` and `rtt-huge-24` copies the whole `0xffff` result and then
fails in the stack motion (`trap "Stack overflow"`), and on `rtt-huge-44`
dies with `SIGBUS`; the checked one refuses all three with `EMEMFLT` before
any byte moves. The legal `rtt-ok` and `nested` programmes are identical on
both binaries (status 33 and 42/0, empty stdout and stderr). The nine
narrow C/Pascal differential cases (hello, recursion, 40 KB locals, heap,
caught divide trap, deep Pascal, `-d` byte-identical disassembly, `-s64`
stack-limit trap, `LOG=1` 18 MB log) are identical stdout, stderr and status
against the pre-change binary.

**Unverified here / still open.** A 32-bit-`long` interpreter build (no
32-bit runtime on this host). `DoRTT` is now safe through `popFRA`, but the
`PI` value it restores is still not range-checked (that is Phase B's "refuse
an invalid/negative PI"); `poprsb`'s `proctab[PI]` reference under `LOGGING`
and the `gto`/`LPB`/`LXL` paths are untouched. `pushFRA`'s destination span
relies on `st_inc()`'s own validation rather than a second explicit check.
Trap-frame words remain writable by the handler by design — only the copy is
bounded. `dump.c`, the data decode and the remaining stack/shadow byte loops
in the table above are unchanged, and `wide.c`, `read.c` and the 4/8 gate are
still frozen.

## Phase A, fourth increment: width-aware diagnostic pointer slots

Implemented on `feat/em44w-w2-objects` on top of `6e0190387` (local commit
only; no 4/8 admission, no reader change, no opcode or operand widening,
`wide.c` untouched). On every legal 2/2, 2/4 and 4/4 fixture the debug output
is byte-identical to the previous interpreter, including `LOG=1`, `RAWSTACK`,
`GDA` and `HEAP`.

**What changed.** The dump routines' pointer displays were the last readers in
`util/int` that decoded a pointer slot with a two-or-four-byte macro
(`p_in_stack`, `p_in_data`, `p_in_FRA` in `memdirect.h`) and that trusted an
extent some *other* part of the dump had derived. They now share one reader:

- `util/int/diagslot.h` `diag_pointer_bits(base, extent, offset, stride, &value)`
  calls `ptrslot_load()` — the same LE codec the execution path already uses —
  with the slot width `psize`, so it decodes exactly `psize` bytes (2, 4 or 8),
  refuses a slot wider than the host's `ptr`, and touches no byte unless the
  whole slot fits `extent`. `diag_stack_pointer`, `diag_data_pointer` and
  `diag_FRA_pointer` supply the three backing arrays and their real extents
  (`ML + 1 - SL`, `HP`, `FRALimit`).
- `dump.c` `std_item`, `gdad_item`, `hpd_item` and `FRA_item` print the value
  the reader returns; `memdirect.h` no longer defines any pointer macro.
- `std_rsb` requires `st_stack_span(dmp_lb, rsbsize)` — the whole Return Status
  Block inside the operand stack — before reading `PI`, `PC`, `LB` or `FIL`,
  and reads those four fields through `diag_stack_pointer`. The `RSB` code
  word and the fixed four-byte `LIN` field keep their macros inside that span.
- `FRA_dump` iterates `min(FRASize, FRALimit)` rows and says so
  (`FRA: only N of M bytes are backed`). `FRASize` is assigned from a guest
  word (`lfr`, `ret`, and an `RTT` trap frame), so it is not by itself a
  statement about the area's allocation: previously a handler that left
  `FRASize > FRALimit` made the next dump read past `FRA`/`FRA_sh`. Only the
  view is bounded; the stored `FRASize` and the transfer refusals are
  unchanged.

**Contracts for the special dump ranges.** One production reader, one
decision per row; a refused slot never reads and never prints a pointer:

| Range | Rule |
| --- | --- |
| uninitialized tag (`UNDEFINED`) | no value is read at all; the row is the undef line, as before |
| partial slot (tag run or `FRASize` shorter than `psize`) | the row falls back to the byte view (`(Dp)`), no bracket |
| raw view (`RAWSTACK`) | only the protection test is skipped; the row's slot decision and the word/tag tests are the same |
| `RSB` not fully backed | `>>RSB: >>>> INCOMPLETE <<<<`, no field read |
| `FRASize > FRALimit` | rows stop at `FRALimit`, header still reports the stored `FRASize` |

**Test-first artifacts.** `tests/wide-model/diagnostic-slots.c` links the real
`util/int` library and drives the real `std_all`/`gdad_all`/`hpd_all` views
with exact-size `calloc` backing (so ASan sees any overread), a `CAL` Return
Status Block, one tagged pointer slot per segment holding the literal bytes
`10 92 54 fe 98 ba dc fe`, a tag run cut short at the end of the stack and the
heap, and a shortened `FRASize`. `diagnostic-slots.py` builds it and asserts,
for 2/2, 2/4, **4/4** and **4/8** (the last not admitted by `read.c`; the
fixture only proves the display has no width assumption):

- every bracketed row in the whole log equals the full little-endian value
  (`37392`, `4266955280`, `18364758546774790672` = `0xfedcba98fe549210`), and
  there are exactly the ten expected rows (four stack views, the saved `PC`
  field in the two raw views, one GDA, one heap, two full FRA views);
- the cut runs and the shortened `FRASize` stay in the byte view, and the raw
  and formatted headers are unchanged;
- `fra-unbacked` reports 16 of 24 bytes backed, prints exactly `FRALimit` rows
  and exits 0 (no sanitizer report under `--sanitize`).

`--baseline-source` rebuilds the same witness from `6e0190387`'s `dump.c` and
`memdirect.h` as a RED control: it must show only the low half of the 4/8 slot
(`4266955280`) and must read past the 16-byte area (24 rows natively, an ASan
heap-buffer-overflow under `--sanitize`). `--baseline <em_int>` replays real
nested-call images (2/2, 2/4, 4/4) with `LOG=1`, twice each (default mask, and
`RAWSTACK=1 GDA=1 HEAP=1 LOGMASK=d2+1*1`): status, stdout, stderr and the
whole `int.log` must match the pre-change binary byte for byte.

**Local receipts** (macOS arm64, `.obj/w2`, staged tools; no 32-bit-`long`
build, no CI, no push). Pre-change interpreter kept as
`.obj/diagnostic-slots/base/em_int`, SHA-256
`8d8ea1f93701e7ddab240f355c235090795dd1bdcee655c49a2888fc5249d337`; the
candidate is `e0ae3cd3b37b90d201cddb792cc965c7a8a4dcc6792b03ef82e393bc1d58d5d3`.

```sh
ninja -f .obj/w2/build.ninja -j4 +em-interpreter          # rebuilds dump.c
python3 tests/wide-model/diagnostic-slots.py --obj .obj/w2  # 47 checks
python3 tests/wide-model/diagnostic-slots.py --obj .obj/w2 --sanitize \
  --baseline-source --workdir .obj/diagnostic-slots/san     # 49 checks
python3 tests/wide-model/diagnostic-slots.py --obj .obj/w2 \
  --baseline .obj/diagnostic-slots/base/em_int              # 59 checks, incl. 6 log diffs
python3 tests/wide-model/pointer-slots.py --obj .obj/w2     # 9/9
python3 tests/wide-model/stack-bounds.py --obj .obj/w2      # 5/5
python3 tests/wide-model/text-fetch.py --obj .obj/w2        # 10/10
python3 tests/wide-model/fra-transfer.py --obj .obj/w2      # 10/10
python3 tests/wide-model/text-extent.py --em-int .obj/w2/staging/lib/ack/em_int \
  --baseline .obj/diagnostic-slots/base/em_int              # 57/57
python3 tests/wide-model/rtt-result.py --staging .obj/w2/staging   # 12/12
python3 tests/wide-model/spec-check.py                      # pass
python3 tests/wide-model/loadfile.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int                   # 8/8 + 18 refusals
python3 tests/wide-model/interpreter.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int                   # 4/4
python3 tests/wide-model/object-link.py --led .obj/w2/util/led/+led/led \
  --ashow .obj/w2/util/amisc/+ashow/ashow \
  --aout2bin .obj/w2/util/amisc/+aout2bin/aout2bin          # OK
python3 scripts/test-em-int-budget.py --staging .obj/w2/staging \
  --output .obj/diagnostic-slots/budget                     # 31/31
python3 scripts/test-em-int-lines.py --staging .obj/w2/staging \
  --output .obj/diagnostic-slots/lines                      # 41/41
```

A wider `LOG=1` differential (untracked, `.obj/diagnostic-slots/log-diff.py`)
compiled hello, a recursive function, a caught divide trap and a nested-call
programme with the staged `ack` and compared both binaries' status, stdout,
stderr and the whole log under the default mask and under
`RAWSTACK=1 GDA=1 HEAP=1`: 8/8 identical, 4 MB to 215 MB of log per case
(about 440 MB compared). No file that formats trap messages or the
disassembly changed in this increment, and `dump.c`'s only text additions are
the FRA clamp line above.

**Deliberately not in this increment.** The 4/8 model is still refused by
`read.c`; no loadfile, opcode, `arg_wi` or `ADP`/`ADS`/`SBS` change. The word
(`w_in_*`, `wsize`) and fixed-four-byte line-number (`LIN_in_stack`) macros are
legacy integer widths, not pointer widths, and are untouched. The
disassembler's own unchecked reader, `mem_ld*`/`push_m`, the remaining
stack/shadow byte loops in the earlier table (`do_logic.c`, `do_comp.c`,
`do_sets.c`, `moncalls.c`, the data decode), `poprsb`'s `proctab[PI]`
reference and all RSB/FRA copies are unchanged. `FRASize` itself is still a
guest word (a huge value is only refused at the transfer, not normalised), and
no 32-bit-`long` interpreter build exists on this host — that build and the
remaining loop checks are what still stand before Phase B.

## Phase B precursor: procedure-index, entry and saved-frame checks

Implemented on `feat/em44w-w2-objects` on top of `e0ae3cd3b` (local commit
only). The shared `CAL`/`RET`/`RTT` path now refuses a procedure identity and
a Return Status Block it cannot trust *before* the table or the block is
indexed. `read.c`, `wide.c`, the 2/2-2/4-4/4 width gate and every frame
layout are untouched: no 4/8 input reaches legacy dispatch in this increment.

**What changed.** `proctab.h` gains one predicate, `pt_valid(pi)` =
`0 <= pi < NProc`, and every table reference is preceded by it:

| Site | Was | Now |
| --- | --- | --- |
| `text.h` `arg_p` | `l >= NProc` only | negative identities refused too; `CAI`/`CAL`/`SIG`/`LPI` share it |
| `do_proc.c` `call()` | "legality already checked" | `new_PI` refused before `proctab[new_PI]` is read |
| `text.c` `newPC()` | indexed `proctab[PI]` directly | refuses `PI` outside the table before the fragment lookup |
| `rsb.c` `poprsb()` | read the block fields, then `PI = st_lds(...)` | refuses a block not fully backed by the stack (`WLBOUT`/`ESTACK`), and refuses a saved `PI` outside the table (`WARGP`/`EILLINS`) before it becomes an index |
| `proctab.c` `add_proc()` | accepted any `nloc` | refuses a negative or non-word-multiple local area with a load-time fatal |
| `dump.c` `std_rsb()` | printed `proctab[pi]` for any `pi < NProc` | a negative saved `PI` prints `>>>> ILLEGAL <<<<` |

The refusal diagnostics are the existing EM classes, so nothing new is
invented: a non-existent procedure identifier is warning 162 / trap
`EILLINS` ("Illegal instruction"), an unbacked base is warning 136 / trap
`ESTACK` ("Stack overflow"), and an entry at or past the text end keeps
warning 172 / trap `EBADPC`. Legal frames take exactly the old path: the
selftest below compares every RSB field and every restored register against
the caller's values for 2/2, 2/4 and 4/4, and the narrow differential and
`LOG=1` log comparison are byte-identical against the pre-change binary.
One precedence changes on an already-failing path: an RSB that is not fully
backed used to trap `EMEMFLT` at the first field read (a program that runs
`RET` on an empty stack), and now reports `ESTACK` before reading anything.
Both exit 1 with a trap message; no gate compares the old text, and no legal
frame reaches either.

The saved-PI check in `poprsb` is deliberately redundant with `newPC`'s for
the value it restores (both refuse the same word, and `newPC` runs next); it
is kept because it states the trust boundary where the guest-writable field
is read, and because `DoRTT` restores through the same routine. Only the
`call` and `newPC` checks are individually observable: removing either one
lets the table be indexed out of bounds (see the sanitizer receipts).

**The Phase B fixture, as an executable RED.** `tests/wide-model/call-tracer.py`
assembles the audit's exact witness with the staged `em_encode` and
`em_ass --wide`, decodes it without ACK, and asserts the recorded facts
before recording the execution state:

```
header (4, 8, 60, 3, 3, 0, 0, 28), procedures [(4, 0), (8, 16), (0, 34)],
entry 0 -> (4, 0), text 60 bytes
legacy em_int          exit 1  "Bad pointersize in loadfile"
em_int --wide          exit 1  "EM44W: requires one entry procedure and no line table"
```

`--wide-expect refuse` (default) requires exactly that: a diagnostic, empty
stdout, and never status 255. This is the RED fixture — it passes while the
runner refuses the image and fails if the image stops decoding, if a
diagnostic disappears, or if 4/8 suddenly executes without the gate being
flipped. `--wide-expect 255` is the Phase B GREEN gate: it requires status
255 with empty stdout and stderr on the shared path, so the transition is one
flag and both directions are tested.

**Narrow mirrors of the same control shape.** The same script runs the
witness's structure on the shared engine for 2/2, 2/4 and 4/4:

- two tags (`7`, `19`) and a caller local's address travel through
  `CAL`/`RET`; the leaf dereferences that local from two frames down and
  checks its value `5`;
- the arguments are packed at `(0, P, P+W, 2P+W)` — a pointer immediately
  after a word, word-aligned but not pointer-aligned — and each call
  cleans `2*(W+P)` bytes;
- with `P == W` (2/2, 4/4) the pointer slots use `LOE`/`LOL`/`STL`, with
  `P == 2W` (2/4) the double-word `LDE`/`LDL`/`SDL`;
- the pointer result is compared with a second constant that differs by one,
  so a matching pair returns 255 (through `cmp`'s `-1`) and an equal pair 0.

Base 255 and 0 for *each* of: changed first tag, changed second tag, equal
constants — 12 runs per the audit's receipt, all with empty stdout and
stderr. A negative procedure identity (`loc -1` repeated to the pointer
width, then `cai`) is refused with `trap "Illegal instruction"`. On the
pre-change binary the same three images instead trap `EBADPC` at a bogus
entry: `proctab[-1]` was read and used as a procedure. That is the RED→GREEN
evidence for the `arg_p`/`call` check at image level.

**Local receipts** (macOS arm64, `.obj/w2`, staged tools; no 32-bit-`long`
build, no CI, no push). Pre-change `em_int` kept as
`.obj/phase-b/base/em_int` (SHA-256 `e0ae3cd3b37b90d201cddb792cc965c7a8a4dcc6792b03ef82e393bc1d58d5d3`);
candidate `762cae4bde40670a49c3686c497eb6c3698f13f4eba8bd963446d94f764899e6`.

```sh
ninja -f .obj/w2/build.ninja -j4 +em-interpreter
python3 tests/wide-model/call-tracer.py --staging .obj/w2/staging      # 19/19
python3 tests/wide-model/call-frame.py --obj .obj/w2 --mutate          # 17/17
python3 tests/wide-model/call-frame.py --obj .obj/w2 --sanitize \
  --mutate --workdir .obj/call-frame/san                               # 17/17
python3 tests/wide-model/stack-bounds.py --obj .obj/w2                 # 5/5
python3 tests/wide-model/pointer-slots.py --obj .obj/w2                # 9/9
python3 tests/wide-model/text-fetch.py --obj .obj/w2                   # 10/10
python3 tests/wide-model/fra-transfer.py --obj .obj/w2                 # 10/10
python3 tests/wide-model/diagnostic-slots.py --obj .obj/w2 \
  --baseline .obj/phase-b/base/em_int                                  # 59/59
python3 tests/wide-model/text-extent.py --em-int .obj/w2/staging/lib/ack/em_int \
  --baseline .obj/phase-b/base/em_int                                  # 57/57
python3 tests/wide-model/rtt-result.py --staging .obj/w2/staging       # 12/12
python3 tests/wide-model/spec-check.py                                 # pass
python3 tests/wide-model/loadfile.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int \
  --baseline-ass .obj/w2/loadfile-base/em_ass                          # 8/8 + 18 refusals
python3 tests/wide-model/interpreter.py --em-ass .obj/w2/staging/lib/ack/em_ass \
  --em-int .obj/w2/staging/lib/ack/em_int                              # 4/4
python3 tests/wide-model/object-link.py --led .obj/w2/util/led/+led/led \
  --ashow .obj/w2/util/amisc/+ashow/ashow \
  --aout2bin .obj/w2/util/amisc/+aout2bin/aout2bin                     # 15/15
python3 scripts/test-em-int-budget.py --staging .obj/w2/staging        # 31/31
python3 scripts/test-em-int-lines.py --staging .obj/w2/staging         # 41/41
```

`call-frame.py` links the real `proctab.c`, `text.c`, `rsb.c`, `do_proc.c`,
`stack.c` and `fra.c`. Probes: `pi-negative`, `pi-high`, `newpc-pi`,
`entry-past-text`, `rsb-span`, `rsb-pi`, `rsb-pi-negative`, `rsb-pc`,
`rsb-lb`, `nloc-unaligned`, `nloc-negative`; each must end in its specific
trap or fatal with no `REACHED` marker. Four mutations remove one check at a
time: without the span check the probe reaches the transfer
(`REACHED poprsb read an unbacked RSB`); without the `nloc` check
`add_proc` accepts the entry. Under ASan the two index checks are
individually visible as the out-of-bounds reads they prevent:

```
ERROR: AddressSanitizer: heap-buffer-overflow  READ of size 8
  #0 ... in call   do_proc.c:71        (no-call-index, probe pi-negative)
  #0 ... in newPC  text.c:52           (no-newpc-index, probe newpc-pi)
```

The sanitized build is ASan-only on purpose: `-fsanitize=undefined` aborts in
`stack.c`'s pre-existing `st_ldu` signed shift when the deliberately negative
saved PI is read (the legacy class recorded in the earlier increment, not in
the new code).

Narrow differential against `e0ae3cd3b` (same images, fixed `argv[0]`):
nine C/Pascal cases 9/9 identical (hello, recursion, 40 KB locals, heap,
caught divide trap, deep Pascal, byte-identical `-d` disassembly, `-s64`
stack-limit trap, `LOG=1` stack dump) and the nested-call shape 6/6. A whole
interpreter built with ASan/UBSan also passes `interpreter.py` 4/4.

**What still stands before Phase B GREEN, and what blocks what.**

| Item | Blocks the restricted tracer | Blocks general 4/8 runtime |
| --- | --- | --- |
| 8-byte operand forms (`ADS 8`, `SBS 8`); `arg_wi`/`ADS`/`SBS` currently reject 8 | yes — the witness's pointer arithmetic and width-limited transfers need them | yes |
| `read.c` admits only 2/2, 2/4, 4/4 | yes — the tracer needs a mode-restricted admission of 4/8 with the legacy gate kept | yes |
| A stack backing above `UINT32_MAX` in guest space (capped, no >4 GiB host allocation) | yes — required by the Phase B gate's stack pointer above 4 GiB | yes (different design) |
| Entry-at-instruction-boundary check (an entry inside an operand is still accepted; only `newPC`'s fragment range is checked) | yes, for the "entry not at a decoded instruction boundary" control | yes |
| `DoADP`/`DoADS`/`DoSBS` checked arithmetic and `SBS` sign/magnitude (still host-`long` semantics in `do_ptrar.c`) | yes — the witness uses pointer add/subtract | yes |
| 32-bit-`long` interpreter build; remaining stack/shadow byte loops (`do_logic.c`, `do_comp.c`, `do_sets.c`, `moncalls.c`, data decode) and the legacy signed shifts in `st_ldu`/`memdirect.h` | no — none sits on the direct-call path this fixture exercises | yes |
| `dump.c`/debug formatting, `LOG=1` parity beyond the six compared cases | no | partly |
| `CAI`/`LPI`, lexical links, `LPB`, nonlocal `GTO`, indirect and trap returns | not for this witness (`CAL` only) | yes, separate slices |

The procedure table, the frame layout (`w + 4*p + 4`), `pushrsb`/`poprsb`,
`popFRA`/`pushFRA`, `newLB` and the `RSB_STP`/`RSB_CAL` exits are now the
same code for the narrow layouts and for the frame the tracer will use — no
second implementation of argument packing, control records or return
transfers was added, which is the audit's Phase B stop condition.

**Deliberately not in this increment.** `read.c` and `wide.c` are unchanged;
no 4/8 image executes; `arg_wi`, `ADP`/`ADS`/`SBS` and the decoder's 1/2/4
operand widths are unchanged; `wide.c`'s single-procedure, zero-local
loadfile restriction is only recorded as the reason it refuses the witness.
No instruction-boundary scan, no `RTT`/`GTO` PI provenance beyond the
`poprsb` check, and no change to the protected-RSB warning behaviour.

## Phase B dependency: full-width pointer arithmetic in shared handlers

`DoADP` and `DoADS` share unsigned pointer addition. For 4/8, `ADS 4`
sign-extends from bit 31 and `ADS 8` consumes all 64 displacement bits;
addition wraps modulo 2^64 without converting arbitrary pointer bits to
signed host values. `SBS 4` and `SBS 8` on 4/8 check sign and magnitude
before consuming the pointer pair and trap on unrepresentable results.
The narrower models keep their old argument and overflow policy.

`tests/wide-model/pointer-arithmetic.py --obj .obj/w2` links the production
handlers and uses the existing interpreter stack with guest addresses above
4 GiB and 1000 host bytes of operand backing. It checks mapped `ADP -4`, raw
add carry/sign/wrap, signed subtraction limits and overflow, result bytes
and tags, SP motion, and an adjacent sentinel. The witness went from 5/16
on the unchanged handlers to 16/16, also with `--sanitize` (ASan/UBSan on
the handlers and stack code). This exercises the existing LP64 `ptr` API;
it does not qualify other host pointer representations.

The loadfile reader, opcode admission and bounded runner remain unchanged.
`call-tracer.py` still passes its 19 refusal/mirror checks; its 4/8 execution
gate now also requires both wrong-tag controls and the upper-half-cleared
control to exit 0 silently. All four 4/8 execution checks remain red due
to the single-procedure restriction. A bounded shared 4/8 admission path,
production stack cap independent of guest addressing, and restricted
dispatch still stand between these handlers and the tracer's exit 255.

(The 4/8 execution checks are green as of the next section; this paragraph
records the state at that increment.)

## Phase B green: restricted shared 4/8 direct-call tracer

Implemented on `feat/em44w-w2-objects` on top of `e5261606a` (local commit
only). The audit's exact witness now runs on the shared engine and
`tests/wide-model/call-tracer.py --wide-expect 255` is green: **35/35**, the
image returning **255** with empty stdout/stderr, and the three value
controls (`wrong-first-tag`, `wrong-second-tag`, `clear-upper-half`)
returning 0. `--wide-expect refuse` (the default) is still 19/19 and the
frozen `--wide` runner still refuses the multi-procedure image with the same
diagnostic, so the normal width gate is unchanged.

**No second implementation of EM semantics.** `util/int/wide-shared.c` is
admission and policy only; every instruction executes through the generated
`DoCases` and the same handlers as 2/2, 2/4 and 4/4 (`call`, `poprsb`,
`pushrsb`, `popFRA`, `pushFRA`, `newLB`, `DoADP/DoADS/DoSBS`, `DoLOC`, `DoLAL`,
`DoLOL`, `DoLDL`, `DoSTL`, `DoSDL`, `DoLDE`, `DoLOI`, `DoCMP`, `DoBNE`,
`DoBRA`, `DoCAL`, `DoASP`, `DoRET`, `DoLFR`, all with the checked `ptrslot`,
`stackmap` and `textfetch` primitives). The bounded runner's own byte stack,
decoder and `dec.rs`-style copies are untouched; `--wide` still uses them.

**Loadfile v3, restricted startup.** `wide.c` now has one reader
(`read_image(fp, shared)`) feeding two entry points:

| Entry | Restriction |
| --- | --- |
| `em_int --wide image` | unchanged: one procedure, zero locals, entry 0, no lines |
| `em_int --wide-shared image` | version 3 4/8; 1..32 procedures; full-width (8-byte) `NPROC`/`ENTRY` records with `entry < np`; no line table; procedure entries strictly increasing from text offset 0 and below `NTEXT`; whole-word locals <= 1 MiB |

The shared entry does not call `init()`: it installs `wsize/psize`,
`wsize*4`-derived offsets via `init_rsb()`, the text and data segments through
`init_text()`/`init_data()`, the procedure table through `init_proctab()` and
the checked `add_proc()`, then `init_stack()`, `init_FRA()` and
`init_AB_list()`, and calls `call(ENTRY, RSB_STP)`. It therefore copies no
`argv`/`environ`, installs no signal handlers, opens no monitor or message
file, sets no line stops and never reads `FLAGS`. `--wide-shared` refuses a
narrow image ("requires a version 3 4/8 loadfile") and a host whose `long` is
not 64-bit, because the shared guest address type is still the existing
unsigned `long`/signed `long` offset pair.

**Capped backing above 4 GiB.** `ML` is `0x10000FFFF` and the host operand
stack is the existing 1000-byte allocation, so no guest window above 4 GiB
implies a gigabyte allocation. `newSP` in shared mode never reallocates: it
zeroes the admitted span (deterministic, no stale globals), refuses growth
past `SL` with `EM44W shared: stack budget exhausted`, and `incSP` always
takes that path. `SZDATA`-derived `HB` keeps data and stack disjoint inside
that window. This is a deliberate fixture cap, not a production memory model.

**Dispatch admission.** `tests/wide-model`'s `mkiswitch` now emits
`EM_OP(DoX, op_x, kind, arg)`; `do_instr` defines `EM_OP` to the original
call, so the 471 generated cases and every existing behaviour are unchanged,
and `inspect_instr()` expands the *same* operand expressions without side
effects (`EM_INSPECT_NONE/EXPLICIT/IMPLICIT`). An implicit stack operand is
refused, so an opcode that also has an explicit form cannot consume a guest
value as its own operand. The scanner walks each procedure from `pr_ep` to
`pr_ff`, records instruction starts in a `[0,DB)` table, and refuses an
unsupported mnemonic or an operand form outside the allowlist; an entry that
points into an operand is refused before execution. Branches (`bra`, `bne`)
and `cal` must land on a recorded start *inside the active fragment*; only
the final procedure may end in the assembler's zero padding after `ret`.

**Instruction policy** (deliberately narrow, all checked before execution):

- operand bytes are counted against `LB - pr_nloc - SP`; `ret 4|8` must consume
  exactly the frame's remaining bytes, so a missing argument or an unpopped
  local is refused rather than silently misread;
- `stl`/`sdl` may only target declared locals, so no store can reach a
  Return Status Block or a caller's argument area (independent of shadow
  logging, which is absent here); `lol`/`ldl` must be backed at runtime;
- `lal` is local-only, `lde` must be inside the data segment;
- `ads`/`sbs`/`lfr`/`ret` accept only `wsize` or `psize`; the entry's `ret`
  is `wsize` because the shared entry keeps the bounded runner's low-byte
  result (`FRA[0]`), not the legacy `ES` convention;
- `loi 4` only, and the popped address must be a backed stack or data span;
- `cmp`, `adp` and `loc` are the only other admitted forms.

Frame depth (16), steps (10 000) and stack bytes are bounded; the three
budget refusals are part of the gate. Warnings are advisory and the shared
path has no message file, so shadow-type warnings are suppressed; fatal
checks and traps still report to stderr, and `fatal()` no longer writes
`int.core` in this mode.

**A legacy UB fix used by the tracer.** `w_in_stack` built a 4-byte word by
shifting a sign-extended `char` (`btos(byte) << 24`), which is undefined for
values with bit 7 set — an instruction word read on the conforming path would
trip UBSan. It now assembles the low three bytes and *adds*
`btos(byte) * 16777216`, the same value for every 32-bit pattern, and the
2-byte form likewise multiplies. No width, sign or byte-order semantics
change for the narrow models.

**Fixture controls now in `call-tracer.py`.**

| Check | Expectation |
| --- | --- |
| witness base | 255, empty stdout/stderr |
| wrong first tag, wrong second tag, upper half cleared | 0, empty output |
| `loc`/`stl`/`lal`/`adp -4`/`sbs 8`/`ads 8`/`loi 4` with a stack pointer above 4 GiB | 5 |
| `bra` to itself | `instruction budget exhausted` |
| self-recursive `cal` | `frame budget exhausted` |
| 956 locals + two words | `stack budget exhausted` |
| `ret 4` on an empty frame | `insufficient operand bytes in frame` |
| `nop` in the stream | `unsupported opcode` |
| `loi 8` | `unsupported LOI width` |
| `stl -12` with four locals | `invalid local or parameter span` |
| branch offset moved one byte past the fragment | `branch target is not an instruction` |
| 4/4 image under `--wide-shared` | refused, `requires a version 3 4/8 loadfile` |
| `ENTRY = 2^32`, `nloc = 5`, entry at text offset 3 | header/`EBADPC` refusals |

**Local receipts** (macOS arm64, `.obj/w2`, staged tools; no 32-bit-`long`
build, no CI, no push). The pre-change interpreter is kept as
`.obj/shared-call-base/em_int`, SHA-256
`2692daa2713c59a53481c9c2180c9b442d95e032ddb070566a532fc5baaa122f`; the
candidate is `8314f94ca285bae00dca4bad6af752bc7232ae9bbef0369ef0192f331fddf3c0`.

```sh
touch util/int/build.py            # new wide-shared.c is globbed
TMPDIR=$PWD/.obj/w2/tmp PYTHONPATH=$PWD/.obj/w2/pylib \
  gmake -f .obj/w2/Makefile OBJ=.obj/w2 PREFIX=$PWD/.obj/w2/staging +em-interpreter
python3 tests/wide-model/call-tracer.py --staging .obj/w2/staging \
  --wide-expect 255 --workdir .obj/shared-call/f7        # 35/35
python3 tests/wide-model/call-tracer.py --staging .obj/w2/staging \
  --workdir .obj/shared-call/r7                          # 19/19 (refuse)
python3 tests/wide-model/call-tracer.py --staging .obj/w2/staging \
  --wide-expect 255 --wide-runner .obj/shared-call/em_int-asan2 \
  --workdir .obj/shared-call/a8                          # 35/35 under ASan
```

`em_int-asan2` is the whole interpreter built with `-fsanitize=address` (the
narrow negative-index mirrors still read a deliberately negative saved PI
through `st_lds`, so the full ASan+UBSan build aborts on that pre-existing
legacy shift, as `call-frame.py` already records). The rest of the gates on
this build:

```
specification            pass
loadfile                 8/8 + 18 refusals
bounded wide runner      4/4
pointer arithmetic      16/16
stack backing            5/5
pointer slots            9/9
checked text fetch      10/10
FRA transfer            10/10
text extent             58/58 (vs. the pre-FRA baseline)
diagnostic slots        59/59
call frame              12 default + 3 mutation probes, exit 0
rtt result              24/24 (vs. .obj/fra-transfer/base/em_int)
narrow C slice          pass (negative control passes)
instruction budget      31/31
line stops              41/41
object link             15/15
```

`rtt-result.py` compares against the pre-`fra-transfer` binary; using
`.obj/phase-b/base/em_int` (which already contains that refusal) reports the
three `rtt-huge-*` baselines as failures, which is a stale-baseline artefact,
not a regression.

**Deliberately not in this increment, and what still blocks production 4/8.**
`read.c` still admits only 2/2, 2/4, 4/4: the production reader, `init()`'s
`argv`/`environ` layout, the real C startup and `ARGV` walking are Phase C.
`--wide-shared` is an explicit opt-in; the default path and the frozen
`--wide` runner are unchanged, and no loadfile is admitted by width alone.
Not admitted: `CAI`, `LPI`, lexical links (`LXL`/`LXA`), `LPB`, nonlocal
`GTO`, indirect and trap returns (`RTT`), `SIG`/`TRP`, monitor and host I/O,
`LOE`/`LAE`/`STE`, block moves, `sil`/`sde`/`sti`, `ass`, the set/logic and
arithmetic families, 8-byte word operations, and any line-table or
`argv`-carrying image. The stack cap is 1000 bytes and the guest window ends at
`0x10000FFFF`, so this is a fixture and not a memory model; a production
implementation needs a real policy (and the pointer-width front-end
emission and target ABI work are separate lanes). The shared guest address
remains the host `unsigned long`; ILP32/LLP64 hosts are refused, not
qualified.

## Phase C increment 1: bounded `argc`, `argv` and empty `envp`

`em_int --wide-shared image.out [args...]` now copies the image name and
supplied arguments into guest memory, not host pointers. It reserves up to
4096 bytes beyond the original GDA for both null-terminated pointer vectors
and word-padded strings. It shares the narrow startup's vector writer and
checked stack pushes. `argc`, `argv` and `envp` are at `AB+0`, `AB+4` and
`AB+12`; the entry consumes 20 argument bytes in the same 1000-byte backing
above 4 GiB as Phase B. Entry locals, RSB and arguments must fit before the
entry starts. Static `LDE` bounds still use the original GDA, and the opcode
allowlist is unchanged. No host environment is inherited and no guest I/O
or monitor call is admitted. Default and frozen `--wide` admission did not
change.

`tests/wide-model/startup-argv.py` uses staged `em_encode` and `em_ass --wide`
to build a hand-written EM entry that forwards the packed frame to a probe.
The probe checks both words of each pointer slot, argument bytes and padding,
both vector terminators and the upper word of a real stack address. It
returns 42 with no output for the matching `argc=3` and image-only invocations;
a changed second string returns 90. Bounds and admission controls distinguish
exact capacity from rejection. The gate went from 4/14 on `3aef64341` to
14/14 on the candidate, also 14/14 with the interpreter built under
ASan/UBSan (leak detection off). The Phase B call-tracer passed 35/35 shared
and 19/19 frozen/default refusal checks. ACK-built narrow `util/int/test/args.c`
matched the baseline and exact stdout for 2/2, 2/4 and 4/4 with two strings and
two environment entries.

This qualifies the restricted startup argument path, not ACK's wide C
startup. `head_ac.e` still needs `sim`, parameter-address `lal`, `loi 8`,
`lae`, `sti` and the runtime `exit` path, which are not covered by this gate.
Nonempty guest `envp` and host services remain separate milestones.

## Phase C increment 2: an ACK C-compiled `argv` startup witness

`tests/wide-model/startup-c-argv.py` compiles `tests/wide-model/startup-c-argv.c`
with the staged ACK driver (`ack -mem44 -Vl8.8p8.8 -O -c.m`) and runs the
linked image under `em_int --wide-shared`. The fixture is header-free and is
itself a model check: `int main(int argc, char **argv)` with a typedef
assertion on `sizeof(int) == 4 && sizeof(char *) == 8`. Its body is
`return argc + (unsigned char)*argv[1];`, so a wrong argument count and a wrong
argument byte give different statuses. The compiled compact EM was decoded and
inspected before any admission change:

```text
 mes 2,4,8
 exp $main
 pro $main,0
 mes 9,12
 ldl 4          ; argv
 lde .1         ; pointer string in the original GDA
 ads 8          ; argv[1]
 loi 8          ; full-width pointer load
 loi 1          ; argv[1][0]
 lol 0          ; argc
 adi 4          ; word addition
 ret 4
```

The C emitter names the entry `$main`; `em_ass` still wants `$_m_a_i_n`, and
the wide path has no runtime to call `exit` or to build `environ`. The test
therefore prepends a five-instruction module of its own (`ldl 4`, `lol 0`,
`cal $main`, `asp 12`, `lfr 4`, `ret 4`) that forwards `argc` and `argv` but
not the empty `envp`. This is a test-only entry shim: no compiler-produced
byte is renamed, rewritten or post-processed, and it is not ACK's startup.
`head_ac.e` with `sim`, `lae environ`, `sti 8` and `cal $exit` stays outside
the witness.

Admission changed in `util/int/wide-shared.c` exactly where the emitted code
required it:

* `loi 1` and `loi 8` are admitted beside `loi 4`. The source extent is
  checked as `is_in_mem(addr, n)` — the data segment before `HP` or the
  checked stack span — instead of a fixed word, and only the declared widths
  1, 4 and 8 are admitted. Because every admitted width is `<= psize`, the
  result still occupies the single pointer slot the instruction consumed, so
  the existing `need = psize` operand accounting and `ret` balance are
  unchanged. `loi 2` and other widths keep the old refusal.
* `adi 4` (word addition) is admitted with `need = 2 * wsize`, so an operand
  underflow traps in the same pre-dispatch check as `ads`/`sbs`. `adi 8` and
  every other width keep the "unsupported ADI width" refusal.
* Everything else is unchanged: the opcode allowlist, `cal`/`lde`/local
  checks, the 4096-byte startup data budget, the `SL` stack backing, the
  10000-step and 16-frame budgets, and the default and frozen refusal of 4/8.
  `ads 8` remains the pointer-arithmetic form; `adi` is only the 4-byte
  integer add the front end emits for `argc`.

Independent checks (`tests/wide-model/startup-c-argv.py`, 15 checks): the
compiled image exits 99 for `alpha` (`argc=2`, `'a'`=97), 100 when only an
argument is added, 124 when only `argv[1][0]` changes to `'z'`, and 2 for a
supplied empty string; the default interpreter still refuses the 4/8 image
with `Bad pointersize in loadfile`. Hand-assembled fixtures isolate the new
forms from the C emitter and the entry shim: `loi 8` of a stack slot holding
47, `loi 8` ending exactly at the stack top, the same load one word past it
(refused "unbacked indirect load"), `loi 1` at the last stack byte and one
past it, `loi 1` of an unaligned `0x00a6` byte returning 166 (zero extension,
not sign extension), `loi 8` with no pointer operand ("insufficient operand
bytes in frame"), `adi 4` of `-1 + 299`, `adi 4` with one operand, and `adi 8`
still refused.

Receipts on this host: the pre-change `em_int` at `e25570095` scores 1/15
(only the default refusal passes; the rest report "unsupported LOI width" or
"unsupported opcode (EM mnemonic 3)"); the candidate scores 15/15, and 15/15
again under a locally built ASan+UBSan interpreter (44 instrumented objects,
leak detection off). The earlier Phase C gate stays 14/14, the pre-change
Phase B tracer 35/35 (`--wide-expect 255`, also with the sanitized build) and
19/19 frozen refusal, `loadfile.py`, `interpreter.py` and the `run.py` slice
exit 0, `rtt-result.py` 12/12, `test-em-int-budget.py` 31/31 and
`test-em-int-lines.py` 41/41.

The sanitized run found one pre-existing undefined behaviour on the new path:
`st_lds` in `util/int/stack.c` shifted a negative sign-extended prefix
(`l << 8`), which UBSan aborts on as soon as `spop(4)` sees a negative word.
It is now `l * 256 + btou(...)`, the same value in every model; the narrow
ACK-built `util/int/test/args.c` at 4/4 produces byte-identical stdout on the
pre-change interpreter. This is not a wide-model requirement and does not
change any admitted form.

What this does and does not say: an ACK-compiled C `main(int, char **)` reads
`argc` and `argv[1][0]` through the bounded shared engine. It does not
qualify ACK C startup or the C runtime. The first remaining unsupported
opcode on that path is `sim` (`op 105`) at the head of `head_ac.e`;
assembling that exact prologue (`loc 1336`, `sim`) and running it reports
`unsupported opcode (EM mnemonic 105)`. `lae environ` and `sti 8` follow, so
`environ`, `exit`-based termination, formatted output and nonempty `envp`
remain unsupported.

## Phase C increment 3: execute the real startup's ignore-mask prefix

Take `SIM` first: it is the first instruction the existing shared allowlist
refuses in `head_ac.e`, and it can be qualified independently of environment
stores, runtime `exit`, and loadfile procedure ordering. The assembler assigns
identities when it first sees procedure names (possibly at a forward
reference), records offsets at definitions, and writes records by identity.
That can produce non-monotonic offsets when linking real startup and its
dependencies. Sorting serialized records alone would change the meaning of
procedure operands and `ENTRY`; this increment changes neither assembler nor
loader and keeps the shared reader's ordered-offset restriction.

The shared runner admits `SIM` and the readback instruction `LIM` through
the existing handlers. `SIM` requires one word of operand bytes in the
current frame and rejects any bits outside the five named in `head_ac.e`;
there is no host preset mask on this path. `LIM` reads the guest mask and
pushes one word using the same capped stack. Default, narrow and frozen
`--wide` behavior are unchanged.

`startup-c-argv.py` assembles the literal `loc 1336; sim` prefix extracted
from `head_ac.e` ahead of the existing argv shim. ACK-compiled `main` still
returns 99 for `alpha`, with empty stdout/stderr. A separate assembled
witness reads the entire mask back, checks replacement and clearing, and
ends on a balanced return. It agrees with the 2/2, 2/4 and 4/4 mirrors.
The control cases refuse a missing operand, another trap bit, and a
high-bit variant of 1336. The expanded gate went from 18/23 to 23/23 and
passed 23/23 under ASan/UBSan. The startup-vector and call-tracer gates
remain green, as do the frozen runner and loadfile byte comparisons.

This executes the real first two instructions, **not** the real startup to
completion. The remainder is a shim: parameter-address `LAL`, the
`LAE`/`STI` store to `environ`, the `_end`/`exit` link dependencies and the
procedure-order restriction still stand between this fixture and a full
`head_ac.e` run. No host environment or service is exposed.

## Phase C increment 4: packed parameter addresses and guest `environ`

The shared VM now allows nonnegative `LAL` offsets only in the initial entry
frame: 0 (four-byte `argc`), 4 (eight-byte `argv`) and 12 (eight-byte
`envp`). The parameter's full span must be backed on the guest stack before
`DoLAL` pushes its address. Existing negative `LAL` and caller parameter loads
are unchanged. The executable witness takes the forwarding sequence from
`head_ac.e`, calls the ACK-compiled `main`, and substitutes a balanced `RET`
for the real exit tail. It checks the empty `envp` separately; substituting
the `argv` slot gives the wrong-value status, not a trap.

A second witness takes `lal 12; loi 8; lae environ; sti 8` from the real
source. Its declared `environ` slot ends exactly at the original GDA limit.
The probe compares the stored pointer against the packed `envp` and reads the
null pointer it points to even with a host-only environment entry set. The
adjacent guest word is unchanged. Storing `argv` produces the wrong-value
status. A separate store of the high guest `&argc`, followed by a full-width
readback and dereference, covers the upper pointer word that is zero in the
actual startup vector address.

`LAE` is admitted only in the entry procedure and only for aligned addresses
within the original globals, after the reserved LIN/FIL slots. `STI` is
restricted to the initial entry frame and exactly one pointer-sized value.
It requires both full operand slots before reading the destination, then
checks the whole write against that same original GDA extent, not `HP`.
Neither startup vectors nor stack are eligible destinations. The loadfile
does not preserve data symbol extents; the GDA is the runtime write boundary,
and `environ` is a declared slot in the witness, not a VM-recognized symbol.
The shared handlers perform the instructions; no generic I/O, host environment,
production reader changes or frozen-mode changes are involved.

The LAL witness first went from 23/26 to 26/26. The store cases first failed
on `LAE`; the expanded gate passed 34/34 natively and under ASan/UBSan (44
objects, leak checks disabled), including the 2/2, 2/4 and 4/4 mirrors.
The startup-vector gate passed 14/14, the call tracer 35/35 shared and 19/19
frozen/default, and the line-stop and budget gates 41/41 and 31/31. The
loadfile byte comparison and frozen interpreter gate also passed.

**Next real blockers.** A local link probe with the real preprocessed
`head_ac.e`, the ACK-built `environ.c` and `$main` first reported unresolved
`_end` and `$exit`. Supplying a width-adjusted `em_end.e` object and a
link-only `$exit` stub produced a sorted loadfile, which the shared VM refused
at admission: `procedure must end at a return boundary`. Real startup ends
in a non-returning `cal $exit`, not a `ret`; accepting that tail requires a
bounded termination contract, not just dropping the return-boundary check.
The same modules linked with the stub before `$main` produced non-monotonic
procedure offsets in ID order and were refused even earlier. Qualifying that
link layout is a separate assembler/reader prerequisite: preserve `CAL` and
`ENTRY` identities when deriving text extents. The link stub was not run;
no real runtime `exit` or complete C startup was qualified.

## Phase C increment 5: procedure identities and checked text extents

The v3 reader keeps records in `em_ass` identity order. It sorts a separate,
bounded view by start offset, requires coverage from offset zero and unique
starts strictly before `NTEXT`, then sets each exclusive end to the next
start (or `NTEXT`). The shared VM installs those checked extents without
changing `CAL` or `ENTRY` indices. Only the fragment ending at `NTEXT` may
have assembler zero padding after `RET`. The narrow and frozen readers,
instruction admission rules and return contract are otherwise unchanged.

`procedure-order.py` independently decoded the assembler output as
`[(0,0),(0,26),(4,5)]` in ID order (`locals,start`), `ENTRY=2`, `NTEXT=32`.
The first procedure's forward call assigns ID 1 to the last text fragment,
which has two assembler pad bytes. The middle text fragment (entry) checks
34 and 23 from separate direct calls and returns 73 with empty output. The
2/2, 2/4 and 4/4 mirrors also exit 73. Controls cover a duplicate entry or
non-entry start, no start at zero, a start at `NTEXT`, an out-of-range
`ENTRY`, and a zero byte after a non-final fragment's last `RET`.

Local receipts: the saved `61d8f97a2` interpreter passed 10/16 (the positive
4/8 image failed on the unsorted-offset check); the candidate passed 16/16
natively and with ASan/UBSan (44 instrumented objects, leak checks off).
C startup witnesses passed 34/34, startup vectors 14/14, shared and frozen
call tracers 35/35 and 19/19, narrow text extent 57/57 (three differential
exclusions), line stops 41/41 and instruction budgets 31/31. `loadfile.py`
and `interpreter.py` also passed.

Replaying the previous non-monotonic `head_ac.e` link probe (`ENTRY=0`,
offsets `0,28,27`) now reaches `procedure must end at a return boundary`,
instead of failing on descriptor order. It is still rejected during text
admission, before the link-only `$exit` stub can run. This removes the
ordering blocker only; no startup termination or host service is enabled.

## Phase C: status-only termination through ACK libc

The preceding shim milestone ran the real `head_ac.e` through a test
`$exit` leaf; it could link but not execute `exit.c` and `_exit.e`. The
ACK-decoded `exit.c` output for 4/8 (`-mem44 -Vl8.8p8.8 -O -c.m`) loads
each zero-initialized callback slot and an eight-byte zero (`LDE`),
compares via `CMS 8`, and uses `ZEQ` to skip `CAI` when the slot is null.
The first slot is for `atexit`, the second for stdio cleanup. The compiled
tail is `LOL 0; CAL $_exit; ASP 4; RET 0`; the EM `_exit.e` leaf is
`LOL 0; LOC 1; MON`. Neither the cleanup nor the return after `_exit`
is reachable during a successful status-only run.

Admission discovers procedure roles from the checked text, not symbol
names or a byte signature for `exit.c`. Entry's final direct call can
target the sole existing status-only leaf or one intermediate relay.
Only the relay may contain `CMS 8`, `ZEQ`, guarded `CAI`, or a void return.
Branches stay within their procedure; the relay has exactly one direct
call site to the leaf and no other direct calls. Only entry's final call
may enter the relay. The VM checks for exactly one word at each terminal
call, refuses a reached `CAI` or relay `RET` before dispatch, and intercepts
the leaf's selector 1 without a host monitor call or caller continuation.
The image reader materializes initialized GDA bytes (including zero fill);
the shared engine marks them defined in the shadow map so `CMS` observes
the actual bits. It does not infer pointer or ROM tags. The frame, step,
segment and startup bounds and the default/frozen refusals are unchanged.

The unmodified startup sources and ACK-compiled argv witness exit
99, 100, 124 and 2 with empty stdout/stderr. Additional calls through the
same real libc closure yield 0, 255 and 73 for status words 0, -1 and
305419849. Independently loading each real callback slot with a non-null
token (including a high-word-only token) reaches the disabled `CAI` and
is refused. No routine is registered or run: wide `em_ass` still refuses
procedure initializers. The suite retains the status shim and default
and frozen mode controls, and checks relay call isolation, status width
and refusal of a reached continuation.

Local receipt (macOS arm64; no CI/push): save the 1305c7542 `em_int`
before rebuilding. Then run:

```sh
TMPDIR=$PWD/.obj/w2/tmp PYTHONPATH=$PWD/.obj/w2/pylib \
  gmake -f .obj/w2/Makefile OBJ=.obj/w2 PREFIX=$PWD/.obj/w2/staging +em-interpreter
python3 tests/wide-model/startup-exit.py --staging .obj/w2/staging \
  --em-int .obj/phase-c-libc/baseline-em_int --workdir .obj/phase-c-libc/red
python3 tests/wide-model/startup-exit.py --staging .obj/w2/staging \
  --workdir .obj/phase-c-libc/green
```

The saved baseline passed 24/36 and refused the real run at `CMS`; the
candidate passed 36/36, also 36/36 with 44 interpreter objects rebuilt
with ASan/UBSan. Startup C argv 34/34, startup vectors 14/14, procedure
order 16/16, shared/frozen call tracers 35/35 and 19/19, native budget
31/31 and line stops 41/41 also passed. This was a status-only increment,
not production Phase C.

## Phase C: bounded stdout through ACK EM `write`

`startup-stdout.py` compiles a C caller with ACK's `unistd.h` and an actual
4/8 header model (the test asserts 8-byte `size_t` and `ssize_t`). The EM44
driver's C layout override does not change its CPP width macros; the gate
invokes ACK CPP and `em_cemcom.ansi` with matching widths. The image links
unmodified `head_ac.e`, `environ.c`, `exit.c`, EM `_exit.e`, `write.e` and
`errno.e`; only the unused `_end` marker is a fixture. With null exit callbacks
and an empty guest environment, two writes read the passed guest argv bytes
and produce exactly `b'ACK 4/8\n'` or `b'out!\r\n!?'`, then exit 19.

Admission recognizes one zero-local procedure matching the decoded 4/8
`write.e`, including both branch targets and the final `RET 8`. The caller
must supply the full 20-byte `(fd, buffer, count)` packet at offsets 0, 4 and
12 and leave room for the RSB and write temporaries. The shared handlers
execute the real `LAL`, `LOI` (including its 12-byte packed fd/pointer
load), branches and return. The restricted runner intercepts selector 4
instead of calling `DoMON`; it checks fd 1, the full-width count against a
cumulative 256-byte budget, and the complete source span in initialized guest
data (image or startup data, excluding LIN/FIL, not stack or unused heap).
Only then does it copy and emit bytes to host stdout. Success supplies the
eight-byte count and zero error word; the write procedure's `CUI 8 -> 8`
keeps that bounded count. No other conversion or monitor service is enabled.
A host output failure aborts the run rather than retrying or entering guest
`errno` handling; earlier successful writes are not rolled back.

Local receipts (macOS arm64, `.obj/phase-c-stdout/`): saved `fbc029799`
runner 4/15 (`red.log`, refuses selector 4 before any output); staged runner
15/15 (`green.log`); ASan/UBSan runner 15/15 (`san-stdout.log`, 44 instrumented
interpreter objects, leak detection off). The primary red and green loadfiles
were byte-identical. The independent EM controls verify a binary payload
including NUL and `0xff`, the full eight-byte result (also for count zero),
an exact 256-byte cumulative boundary, and refusal before output from the
over-budget or out-of-span write. Startup-exit passed 36/36 native and
sanitized; shared/frozen call-tracer 35/35 and 19/19, startup C argv 34/34,
startup vectors 14/14, procedure order 16/16, narrow budget 31/31 and line
stops 41/41, loadfile and frozen interpreter gates also passed. Default and
frozen 4/8 refusals remain unchanged.

Not qualified: guest stdio (`FILE` setup, buffering, formatting and flush),
callback registration/dispatch (including stdio cleanup via `__exit_stdio`),
POSIX short writes and `errno`, stack-sourced buffers, additional monitor
services, nonempty env, indirect/lexical control, trap/return and nonlocal
unwind. This proves the success ABI of the guest `write` glue, not a general
host I/O interface or production Phase C.
