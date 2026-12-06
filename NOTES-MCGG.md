# mcg register allocation: the two failure messages (PLAN P3)

This note records what the two reported failures mean, which function decides
them, and what the allocator does instead once it is fixed.  It was written
before the fix, from the source and from `-d R` traces; the measured results
are appended per milestone.

Tree: `~/code/local/ack-mcgg`, branch `feat/mcgg-spill-reload`.
All commands were run there, with `.obj/nat` built by the documented
`+compiler` line; outputs below are copied from the terminal.

## 1. The two messages

Both are `fatal()` calls in `mach/proto/mcg`; neither is a message from the
architectural backend.

### 1.1 "vreg %d still in stacked hreg %s at hop render"

    mach/proto/mcg/hop.c:246, hop_render()

`hop_render()` turns one hop (one selected machine instruction) into assembly
text.  Its `INSEL_VREG` case (`hop.c:237`) resolves a `%V` substitution -- a
value the instruction template names, i.e. an operand -- to a hardware
register by looking it up in `hop->regsin`, then in `hop->regsout`.  A
stacked hreg is not a hardware register: `reg.c:23 new_stacked_hreg()` sets
`brd = NULL` so there is no assembler name for it, and rendering such an
operand is impossible.

So the message means: *the register allocator left a value in its spill slot
while the instruction it is about to emit still uses that value as an
operand.*  The decision belongs to `pass_registerallocator.c`; the fatal is
only the alarm.

### 1.2 "no register available for phi value"

    mach/proto/mcg/pass_registerallocator.c:96, allocate_phi_hreg()

`assign_hregs_to_vregs()` walks the blocks in dominance preorder.  For a block
it first imports the registers of the values live in (`bb->liveins`), then
gives every phi of the block a register (`bb->phis`, one `struct phi` per
predecessor edge).  `allocate_phi_hreg()` scans `hregs` for a *non-stacked*
hreg that is not in the block's entry map; when all of them are taken it
called `fatal()`.

So the message means: *more values are live on entry to this block than the
machine has registers*, which is normal for a loop or a merge on a small
machine (six allocatable registers on ARMv6-M) and must be handled by
spilling the phi value, not by stopping the compiler.

## 2. Reproduction (M1)

`tests/mcg/regpressure/` holds both reproductions; see its README.  The
important detail is that the Thumb table is the tightest budget in the tree:
`r0`-`r5` are allocatable, `r6` is the platform's address scratch and `r7`
the frame pointer, so a loop join with seven live values is enough.

    ACKDIR=$PWD/.obj/nat/staging .obj/nat/staging/bin/ack -mem44 -c.m pressure.c
    .obj/nat/mach/thumb/+mcg/mcg -o pressure.s pressure.m
    mcg: fatal: vreg %15 still in stacked hreg stacked_1_id_2 at hop render

(`-mlinuxarm` from the original report does not exist in this tree; the EM44
model of `plat/em44` has the same sizes as `plat/mps2-an385` -- w4 p4 l4 f4
d8 s2 -- so the EM produced is the one the Thumb platform consumes.)

The phi message needs the real `printf` core:

    mcg: fatal: no register available for phi value        (doprnt.c)

## 3. What the trace showed

`mcg -d R` prints every hop with its `ins`/`outs` maps and every eviction.
For the minimal case the deciding hop is:

    R: 21 from $4: r%2 r%4 ... w%13 adds %13.0, %2.0, %4.0
    R: considering evicting a register to rehome %13
    R: evicting %2 from r0 so we can use r0
    R: evicted %2 moving to stacked_1_id_1
    R: 21 ... ins: [... %2=>stacked_1_id_1] outs: [... %13=>r0 %2=>stacked_1_id_1]

`%2` is an input of instruction 21 (the template says `adds %13, %2, %4`) and
it was chosen as the eviction victim, then re-homed to a spill slot.  The hop
then names `%2` while the map says "somewhere in the frame" -- the fatal at
render.

`evict()` (`pass_registerallocator.c:99`) is allowed to take a register from a
value that is *only live across* the instruction (its `in` and `out` map
entries are the same vreg, so the instruction does not read or write it).
It was not checking whether the value is also one of the instruction's
operands.  The correct behaviour is exactly the through-only rule: spill a
value that is merely live across the hop, never an operand.

For `doprnt.c` the deciding block is `._vfprintf_I4`:

    R: import hreg r0 for %270, imported from _vfprintf %2895
    R: import hreg r1 for %272, imported from _vfprintf %976
    R: import fallback hreg r2 for %271, imported from ._vfprintf_I157 %2889
    R: import fallback hreg r3 for %273, ...
    R: import fallback hreg r4 for %274, ...
    R: import fallback hreg r5 for %275, ...
    mcg: fatal: no register available for phi value

Eight values are live at the merge.  The correct behaviour is a spill slot for
the phi value, with the edge moves storing into it and the use reloading from
it -- the same machinery the allocator already has for every other eviction
(`find_new_home_for_evicted_register()`), which keeps exactly one stack slot
per vreg (or phi congruence group) so no value ever has to be moved from one
slot to another.

## 4. Two more wrong decisions found on the way

Fixing the two fatals was not enough; the same "a stacked hreg is a register"
confusion occurred in two more searches, and a third, unrelated mcg bug
became reachable once the library files compiled.

* `evict()` and `find_through_reg()` scanned `hregs` for *any* hreg whose
  attributes fit.  Stacked hregs are appended to that same array (that is how
  they get an offset in `layout_stack_frame()`), so eviction could hand out
  another value's spill slot as if it were a register.  Both searches now
  skip `is_stacked`; a through is `add_through_register()`'s business, where a
  stacked hint legitimately means "this value lives in memory across the
  instruction".

* A jump table in `.data` (`csa`/`csb` descriptor blocks) holds the addresses
  of its case targets as plain words.  `pass_eliminatetrivialblocks()`
  rewrites the IR jumps of a trivial block to its target and the dead-block
  pass then drops it, but the data words still name it, so `as` reported
  `undefined symbol ._vfprintf_I73`.  The label is now kept (only for a name
  that a data word really refers to, so no other backend's output changes).

## 5. Milestone commits

    c38f6b62d tests/mcg/regpressure: reproduce the two mcg allocator failures
    (M2)      this note
    (M3)      allocator and label fixes, expectations flipped to pass
