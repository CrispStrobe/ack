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
model of `plat/em44` has the same sizes as `plat/mps2an385` -- w4 p4 l4 f4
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

## 5. M4: what changed in the generated code

The only in-tree users of mcg are the Thumb backend and the C library built for
it; `plat/linuxmips` and `plat/linuxppc` build ncg, so the i386, m68020, mips,
powerpc, ARM and 6500 code generators are not affected at all:

    $ git diff --stat b1b27b76b..HEAD -- mach/proto/ncg mach/proto/cg mach/i386 \
          mach/mips mach/powerpc mach/arm mach/6500 mach/m68020 mach/em22
    (no output)

For the Thumb generator the comparison is direct: the same eight programs
(return-constant, multiply call, fib, arrays, struct copy, switch, initialised
aggregates, strings) through the pre-fix mcg (built from b1b27b76b) and the
current one.  Every difference is one of the two deliberate changes of M3 --

    b <block label>            -> bl <block label>        (32-bit range)
    ldr rX, =<expr>            -> ldr rX, =<expr>
                                  b 1f / .ltorg / 1:      (pool barrier)

-- and after normalising exactly those two patterns the eight assemblies are
byte-identical:

    IDENTICAL-after-normalisation p1 ... p8

The register allocator itself produces the same code for programs that never
reach the limit; it differs only where the old generator aborted.

Checks run on this tree (all green):

    python3 tests/mcg/regpressure/run-tests.py .      2/2 pass
    python3 tests/mach-thumb/run-tests.py .           18 checks pass
    python3 scripts/test-pascal-extensions.py --staging .obj/nat/staging
                                                      14/14 pass
    gmake ... +compiler                               523 ninja steps, rc=0
    ack -mem44 smoke.c / smoke.p, em_int              exit 42 / prints 42

`tests/frontend/check.py` for linux386 and linux68k was **not** run: it needs a
full ACK build on the VPS and those two generators are not part of this
change (see the empty diff above).  The one gap that would matter for them --
the shared `mach/proto/mcg` -- does not build for linux386/linux68k at all.

## 6. M5: the C library and printf on ARMv6-M

The whole C library now compiles for the platform: 130 of 130 sources
(`python3 tests/mach-thumb/sweep.py .`), 227 procedures, and
`plat/mps2an385` builds `libc.a` (305,594 bytes), `libem.a`, `libend.a`,
`libsys.a` and `boot.o` with `plat/mps2an385/+all`.  A printf program compiles,
links (boot.o + libc.a + libem.a + libsys.a + libend.a) and runs on qemu.

Register-pressure headroom that remains (worst objects, spill area / slots):

    584 bytes  146 slots  scanf/doscan.c      (locals 56)
    304 bytes   76 slots  time/strftime.c     (locals 12)
    300 bytes   75 slots  printf/doprnt.c     (locals 36)
    216 bytes   54 slots  math/asin.c         (locals 16)
    192 bytes   48 slots  misc/termcap.c      (locals 1164)

That is a lot of stack per frame: the allocator keeps one slot per value it
evicts and reuses it for the whole function, and on six registers the worst
functions evict 75-146 values.  It works (the C library compiles and simple
programs compute correctly on qemu), but a "slot per vreg" policy is the next
thing to improve -- a liveness-based slot reuse would cut those numbers.

### The blocker: printf prints garbage

`printf("hi\n")`, `fputs("hi\n", stdout)` and a vararg-free `printf` all run
to completion but write kilobytes of image memory instead of the string, so
the `write(fd, buffer, count)` call that stdio makes into
`plat/mps2an385/libsys/write.c` arrives with a bad buffer/count.  A *direct*
`write(1, "hello\n", 6)` from the same compiler prints "hello" correctly, so
the mismatch is between the library's stdio (putc/flushbuf) and the platform
function, not in the console itself.  It is the next thing to root-cause; the
console path below it is verified.

Measured on qemu 11.0.2 while getting this far (all recorded here because they
cost time):

* `-semihosting-config target=native`: SYS_WRITE0 (0x04, r1 = string) prints.
  SYS_WRITE (0x05) reports every byte as written and prints nothing, in both
  its register form (r1/r2/r3) and its block form (r1 = block).  The console
  therefore goes through SYS_WRITE0 one character at a time.
* SYS_EXIT_EXTENDED (0x20) exits with the status only when the parameter block
  is in static data; a block built on the stack exits 0.
* The platform name must be a C identifier: the shared front-end description
  passes `-D__{PLATFORM}`, so the platform is `plat/mps2an385` now (the qemu
  machine name is still `mps2-an385`).
* The assembler's literal table was sized per file (512) and overflowed on
  scanf; it is 8192 now.

## 7. Milestone commits

    c38f6b62d tests/mcg/regpressure: reproduce the two mcg allocator failures
    7da4d58cb doc: what the two mcg allocator messages mean (M2)
    dc1a052be mcg: never evict a value the current instruction reads or writes
    9d7e832b7 mcg: give a phi value a spill slot when no register is free
    9dc3abc47 mcg: keep the label of a block merged away while a switch names it
    6ace16fe9 thumb: long jumps, and the platform headers libc needs
    c1c07dff1 thumb: spill-slot addresses, float memory class
    979322b33 mcg: give every spill slot a frame offset
    07f12d46a thumb: keep every literal within reach of its ldr
    e68191516 mps2an385: rename the platform, build its C library and console
