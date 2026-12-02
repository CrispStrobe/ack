# i51 register allocator: design sketch (I51-PLAN M3.11)

## Why

mach/i51/be translates EM one instruction at a time. Values live on the EM
stack in xdata, and almost every operation is a call into libem. The M3.9
rounds (held top of stack, leaf locals in idata, register arguments) made
that path cheaper, but the sweep still shows 4.2x SDCC's cycles and 3.1x
its size. The rest of the gap is structural: SDCC keeps values in
registers and internal RAM and emits the 8051 instructions inline.

## Shape

A second code path in mach/i51/be, per procedure, next to the existing
one. The translator already buffers the whole file (M3.9), so each
procedure can be compiled as a unit:

1. **Build an IR.** Simulate the EM evaluation stack symbolically over each
   basic block, turning the stack code into expression trees over virtual
   registers (8-, 16- and 32-bit). Basic blocks are split at labels and
   branches. Where the stack is not empty at a label (rare in C), the
   procedure falls back.
2. **Choose variables.** Locals and arguments whose address is never taken
   (no `lal` of them, no `lxl` or `lxa` into the frame) become variables
   eligible for registers. The others stay in the frame.
3. **Liveness and allocation.** Compute liveness over the control-flow
   graph, then run linear scan over two register classes:
   - **Fast:** R2 to R7 (R0 and R1 stay free for indirect idata access;
     the runtime's scratch use of registers must be respected and
     documented).
   - **Slower:** an idata pool, "virtual registers" in direct-addressed
     internal RAM. It must coexist with the leaf block and the hardware
     stack, so the idata map has to be re-planned.

   Spilled values go to the existing frame in xdata.
4. **Select instructions.** Emit inline 8051 code for 8- and 16-bit moves,
   add/subtract, compare-and-branch (CJNE, or SUBB with the carry), logic,
   shifts by constants, increment/decrement, loads and stores of globals
   (through DPTR) and of frame slots.

   Keep runtime calls, with a register convention, for multiply, divide,
   32-bit operations, block copies, sets and anything rare.
5. **Calls and frames.**
   - **Leaves:** keep everything in registers and idata; there is no frame
     unless something spills.
   - **Non-leaves:** values live across a call are callee-saved. The
     prologue pushes the registers and idata slots the procedure uses onto
     the EM stack; the epilogue restores them. This keeps recursion and
     interrupts correct without whole-program analysis.
   - **Exported procedures:** the EM calling convention stays at their
     boundaries. File-local calls may use register arguments, as M3.9
     does.
6. **Fallback.** Any procedure using something the new path does not
   handle uses the existing translator, unchanged. That includes floats,
   `lxl`, `lxa`, `gto`, `lor`/`str`, unsupported sizes, and non-empty
   stacks at labels. Correctness never depends on coverage.

## Milestones and DoD

- **R1, IR round trip.** The IR is built for every procedure and emitted
  back through the existing per-instruction path.

  *DoD:* identical output (byte-identical .s) on the whole plat suite and
  the libraries.
- **R2, inline 16-bit ALU.** Expression temporaries live in registers
  within basic blocks; locals stay in the frame.

  *DoD:* all checks pass, and the sweep improves.
- **R3, register-allocated variables in leaves.**

  *DoD:* all checks pass, and the sweep improves.
- **R4, non-leaf procedures with callee-saved registers.**

  *DoD:* all checks pass, and the sweep improves.
- **R5, peephole pass over the emitted 8051 code.**

  *DoD:* all checks pass, and the sweep improves.

Overall target: at most 2x SDCC's cycles and 2x its size on the sweep,
with no test lost.

"All checks" means:

- `+all` builds;
- the plat suites for stc12, stc15, stc89, stc15w and mcs51 pass;
- every parity column passes;
- the examples and the bw-board circuit check pass;
- doc/I51-PARITY.md is regenerated.

Correctness gate: a generated-program differential test. Random C
expressions and loops run on em22-vm (the reference) and on native i51,
and the outputs must match. It is added to CI.

## Risks

- **Register clobbers.** The runtime clobbers registers in ways that are
  only partly documented. R1 must start with a written per-routine table
  of the registers each libem routine clobbers, kept beside libem.
- **The SFR window.** Constant accesses in 0xFF80..0xFFFF must still
  become MOV direct; non-constant ones must still trap.
- **Interrupts.** .isave must save every register and idata slot the
  allocator can use.
- **Size.** Inline code is bigger than a call. Selection must prefer a
  call where the inline form is longer and not hot (at -O, size over
  speed for rare paths).

## Status

- **R1 (2026-11-30): done.** `mach/i51/libem/CLOBBERS` lists, per
  runtime routine, the registers and state it may change; it is
  generated from the sources by `scripts/i51-clobbers.py`, and
  `--check` fails when it is stale. The second code path,
  `mach/i51/be/ra.h`, is in the build but off unless `I51_RA` is set;
  with it off every test image is unchanged except core/brk and
  core/calloc, which change because of a fix that came with it:
  a procedure containing `rtt` (a trap handler, e.g. sbrk's) is
  never a frameless leaf, since `.rtt` unwinds a frame. Three
  runtime helpers for the new path (`.pushab`, `.popab`, `.dptrwin`)
  are linked only when used. `scripts/i51-fuzz.py` is the
  differential test (random C on util/emvm against native i51).
  The IR is a compile-time model of the EM stack rather than
  expression trees: it gives the same code for the cases that
  matter (temporaries in registers, operands folded into
  instructions) with much less machinery.
- **R2 (2026-11-30): done.** The second path is on for every procedure
  (`I51_RA=0` turns it off). Temporaries live in R2..R7 and R0:R1; 16-bit
  add, subtract, logic, negate, complement, shifts by 1-3 and 8-11,
  compare-and-branch, compare-and-set, loads and stores of locals,
  globals and through pointers (with the SFR-window trap for pointers),
  byte/word conversions and `lof`/`stf` are inline; multiply calls
  `.mul16` with operands in registers, divide and other shifts the
  first path's routines with HIN/HIN2/HOUT. Anything else (32-bit
  operations, sets, blocks, `lxl`...) pushes the model and is emitted
  by the first path, so there is no per-procedure fallback to take:
  coverage is per instruction. The runtime libraries are compiled the
  same way. Sweep (26 tests both compilers pass): cycles 4.20x -> 2.79x
  SDCC's, size 3.09x -> 2.72x; every test is faster (-8% to -74%;
  intops -30%, table -63%, intcmp -74%); sizes fall for 29 tests and
  rise for 3 (structcopy +14%, calloc +7%, bug-157 +3%), inline code
  being longer than a call where little is folded. All plat suites,
  parity columns, examples and 37/37 fuzz programs pass.
- **R3: no separate change.** Leaves have kept their locals and
  arguments in idata (0x30..0x3F) since M3.9, and the second path reads
  them lazily as instruction operands (`add a,0x32`), which on the 8051
  costs the same cycles as a register; keeping them in R2..R7 instead
  would only collide with the temporaries and the runtime's use of them.
- **R4 (2026-11-30): done.** Four parts:
  - *Variable pool:* a procedure with a frame keeps up to 8 of the front
    end's register candidates (`mes 3`; arguments used at least 5 times (3 since size round 4),
    locals 3) in idata 0x40..0x4F, callee-saved in extra frame words; the
    hardware stack now starts at 0x50. Procedures with a non-local goto
    target (`mes 11`: setjmp, Pascal) or calling topsave/topload
    (coroutines) save and restore the whole pool, since frames between
    can be abandoned without restoring it.
  - *Light procedures:* a non-leaf procedure reached only by direct calls
    in its file, with 2 or 4 bytes of arguments and at most 4 plain
    2-byte variables, gets no EM frame: arguments in R6:R7 (R4:R5), its
    variables in pool slots saved with PUSH/POP, the result in R6:R7.
    (fib in intops.)
  - *Temporaries across calls:* register items below a call's arguments
    are kept on the hardware stack, constants and pool variables in the
    model, instead of going through the EM stack.
  - *Merge labels:* a label where the EM stack holds one word and only
    `bra` and fall-through arrive (`c ? a : b` as a value) takes it in
    R6:R7; the depth comes from simulating the procedure's stack effects.
  Sweep: cycles 2.79x -> 1.34x SDCC's, size 2.72x -> 2.68x. intops -67%
  (fib's calls), table -24%, calloc -9%, volatile -7%; setjmp +2.3%
  cycles and +2.8% size (it saves the whole pool); no other test slower,
  every size down except setjmp. One bug found by the parity check on
  the way (a byte `sti` counted as 3 stack bytes in the depth
  simulation); the fuzz test now has the loop shape that showed it.
- **R5 (2026-11-30): done.** A peephole pass over each procedure's text
  from the second path (`mov a,#0` -> `clr a`, a reload of a register
  just stored, a DPTR copied out and straight back, a jump to the next
  line, `lcall .unwind; ret` -> `ljmp .unwind`; `I51_PEEP=0` turns it
  off), and two cuts in what every program links: the interrupt vectors
  jump to `.vec_<handler>`, which mach/i51/be emits with each handler it
  compiles (save, call, restore) and libem's default member defines as
  `reti`, so a program without handlers links no `.isave`/`.irestore`
  (a handler in assembly must define its `.vec_` label); and `loc n;
  mon` for exit, read and write calls the routine directly, so `.mon`
  and the calls not made stay out. Sweep: size 2.68x -> 2.21x SDCC's,
  cycles 1.34x -> 1.30x; every test smaller (-8% to -24%) and faster
  or equal; the empty program 2575 -> 1954 bytes.
- **Size rounds (2026-12-01).** See I51-PLAN M3.11. In this path:
  inline shifts by 4..7 and 12..15; bare procedures (no locals and no
  frame access: no `.pro`, `ret` is RET); frame addresses (`lal`) as a
  model item (VF) folded with constants; an upper bound on address
  items, so that a pointer known to stay below 0xFF80 needs no SFR
  window check; pool save and restore through `.prop`/`.poolld`/`.unwp`;
  and a peephole rule that stores A straight into a direct address at a
  register's last use. Sweep: size 2.21x -> 1.51x SDCC's, cycles 1.30x
  -> 1.09x.
- **4-byte values in registers (2026-12-01).** A long or float is two
  model items, the high word below the low one as on the EM stack; in
  registers it is R4..R7 or R0..R3 (low word in R4:R5 or R0:R1). Loads
  (`ldl`, `lde`, `loi 4`, `ldc`, `lfr 4`) put it there with one call
  (`.ldlr`, `.ld32`, ..., the same size as the call that pushed it),
  stores, `ret 4` and the 32-bit add, subtract, multiply, divide,
  remainder and compare, the float operations, negation and the
  float/integer conversions take it from there through register forms
  of the libem routines (`.adf4r`: a in R4..R7, b in R0..R3; `.adf4s`
  the other way round; a still on the EM stack is popped into the free
  set). Results stay in R4..R7; flushing one is a single `.push32`.
  A load takes the register form only when the next instruction (or
  the one after a second load) uses the value there; otherwise the
  first path's load, which pushes in the same call, is smaller.
  Conversions between 2 and 4 bytes are model operations (a zero or
  sign word below the value, or the high word dropped), and `tlt tge
  teq tne` on a register word (after `cmf`, `cmi 4`) are inline.
  Sweep, stc12, over the 33 tests both compilers pass: size 1.50x ->
  1.48x SDCC's, cycles 1.80x -> 1.53x. floatbench 4852 -> 4850 bytes,
  1.10M -> 0.88M cycles (-20%; SDCC 3862 bytes, 0.47M); i51/float
  -10% cycles, -2% size; andbool -4% size, -23% cycles; i51/irq -25%
  cycles; the float conversion tests -6% to -9% size, -19% to -24%
  cycles. Larger: doublecmp +42 bytes, i51/idata +53, foldoverflow
  +12, intops +9, structcopy +3 (the register forms' library pieces
  where a program uses few of them).
