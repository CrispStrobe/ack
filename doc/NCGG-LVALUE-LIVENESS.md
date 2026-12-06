# Lvalue tokens and register liveness in ncgg / ncg

This note explains a class of mis-compilation that affected the ARM backend
(`mach/arm`), where it made every Modula-2 program that uses `InOut.WriteString`
or `InOut.WriteInt` crash under Linux, and it describes the fix.  The fix is in
one code table, but it is about an invariant that every ncg table has to keep,
so it is written down here for the next backend.

Files: `util/ncgg` (the table compiler), `mach/proto/ncg` (the code generator
that is driven by the compiled table), `mach/arm/ncg/table` (the ARM table),
`tests/ncgg/lvalue-liveness.py` (the regression).

## 1. What the code generators keep between instructions

`ncg` is a peephole-optimising pattern code generator.  It does not emit one
piece of code per EM instruction: it matches an EM instruction against the
patterns of the machine table (`util/ncgg` compiles `table` into
`tables.c`/`cgg_cg.c`) and, crucially, **it leaves the values that EM would
have on its stack in machine registers**, on a simulated stack ("the fake
stack", `fakestack` in `mach/proto/ncg/`).  An item on that stack is a
*token*:

* a *register frame* (`t_token == -1`, the register number in `t_att[0].ar`), or
* a table token such as the ARM table's `regrel = { GENREG reg; ADDR ind; }`
  whose attributes may themselves be registers.

Registers are counted: `tref()` in `mach/proto/ncg/subr.c` calls `chrefcount()`
(`mach/proto/ncg/reg.c`) for every token that is pushed, popped or rewritten,
so `machregs[n].r_refcount` is the number of tokens on the fake stack that
mention register `n`.  Two places read it:

* `match()` (`mach/proto/ncg/subr.c`) — a register frame matches a pattern
  operand only if the register is in the operand's set *and* either the set is
  a plain property or `getrefcount(reg) <= 1` (the one reference is the
  operand being consumed);
* `DO_ALLOCATE` (`mach/proto/ncg/codegen.c`), the case that implements a
  table's `uses` clause: it only offers registers with `getrefcount(reg) == 0`,
  and a *forced* register (one a coercion tuple proposed) is rejected with
  `BROKE()` when its count is non-zero.

## 2. The invariant

> **A register may only be written by code that ncgg allocated it for, and the
> reference count keeps it busy until the last token that mentions it has been
> consumed.**

"Allocated it for" means: the register came out of `DO_ALLOCATE` (a `uses`
clause, `%a`, `%b`, ...) or it is the destination of an instruction operand
declared in the table.  Code that writes a register *outside* those
declarations — a literal register name in a `gen` string of a move, a stacking
rule or a coercion — is invisible to the allocator, and it destroys whatever
value the count was protecting.

Deferred memory operands make this sharp.  `lof` (and `loe`, `lal`, `lae`,
...) yield an *lvalue*: a token that describes where the value is, not the
value.  In the ARM table:

    pat lof
    with GENREG        yields {regrel, %1, $1}
    with exact addr_local   yields {lb_local, %1.ind+$1}
    ...

The first alternative materialises the base of the lvalue into an allocated
register (`%1`, via the `from lb_local uses GENREG gen LDR %a,...` coercion)
and keeps the token `regrel{reg, offset}` on the fake stack until a later
instruction consumes it — `ldf`, `stf`, `sti`, `ldi`, `mlu`, or the address
coercions used by a store.  The register legitimately holds a live address for
as long as that token exists, and the reference count is what says so.

## 3. The bug

The ARM table used R11 as its push scratch register:

    STACKINGRULES
    from const4 to STACK
        gen move %1, R11
            STMFD {autoid, SP}, {reglist1, R11}
    from regconst (%ind > 0) && legal(%ind) to STACK
        gen ADD R11, %1.reg, {fitcon,%1.ind}
            STMFD {autoid, SP}, {reglist1, R11}
    ... (43 lines in 20 move, stacking and coercion rules)

and R11 was a `GENREG` member, so the allocator was allowed to place values in
it.  Two operands of one instruction are materialised in sequence; when the
first one took R11, the table's scratch write for the second one destroyed the
address before the lvalue was dereferenced.  Reduced to EM (the shape of
`new_stackptr` in `lang/m2/libm2/confarray.c`):

    lol 0        ; the open-array descriptor pointer
    lof 8        ; p->highminlow      (lvalue, base in R11)
    loc 1
    adu 4        ; materialises the sum through a stacking rule
    lol 0
    lof 12       ; p->size            (another lvalue)
    mlu 4

with the old table (`tests/ncgg/lvalue-liveness.py` case `field-arith`):

    LDR R11,[R13,#8]     ; base for lof 8
    LDR R0,[R11,#8]      ; the field
    LDR R11,[R13,#8]     ; base for lof 12 -- pending, cannot be touched
    ADD R11,R0,#1        ; 'from regconst ... to STACK' writes R11
    STMFD R12<,{R11}
    LDR R11,[R11,#12]    ; reads p->size through the clobbered base

A wrong size means a wrong `asize`, the descriptor is built at the wrong
address, and the following store goes through garbage.  i386, m68k, mips and
powerpc never showed it because their stacking rules take a register from
`ncgg` (`uses REG` / `uses GENREG`) instead of assuming one.

## 4. Why "take R11 out of GENREG" is not the fix

The obvious repair — make R11 not allocatable by removing it from `GENREG` —
does not compile.  `GENREG` is not only the allocation set, it is the *type*
of every operand and token attribute: `move %1, R11`, `{regind, R11}`,
`{reglist1, R11}` all need R11 to be a `GENREG`, and ncgg rejects the table
with `No such move defined` and `Attribute regind.reg given wrong type of
value`.  Widening every affected operand type is a rewrite of the table, and
it is unnecessary: the allocator does not read the type of a register, it
reads its membership in the property named by a `uses` clause.

## 5. The fix

Split the two roles.  `GENREG` keeps every general register it had (R0-R11),
so every operand shape still typechecks; a new property `VREG` holds the same registers
*without* R11, and every `uses` clause in the table asks for `VREG`:

    PROPERTIES
    GENREG                  /* All 16 user registers */
    VREG                    /* General registers ncgg may allocate to values */
    REG                     /* Allocatable registers */
    SREG

    REGISTERS
    R0,R1,R2,R3,R8,R9,R10   :GENREG, VREG, REG .
    R4,R5,R6,R7             :GENREG, VREG regvar(reg_any).
    R11                     :GENREG, SREG .

(ncg builds `reglist[propno]` from the property named in `uses`, so this is the
whole mechanism.)  R11 keeps `SREG`, the property the 1990 table declared for
it and never used.  With no value ever placed in R11, the hard-coded scratch in
the push rules cannot collide with anything, and the pending lvalue keeps its
base:

    LDR R0,[R13,#8]      ; base for lof 8
    LDR R1,[R0,#8]       ; the field
    LDR R0,[R13,#8]      ; base for lof 12
    ADD R11,R1,#1        ; scratch in a register ncgg never allocates
    STMFD R12<,{R11}
    LDR R11,[R0,#12]     ; the base survived

No C code changed: `getrefcount`/`chrefcount` (`mach/proto/ncg/reg.c`),
`match()` (`mach/proto/ncg/subr.c`), `DO_ALLOCATE` and `DO_TOKREPLACE`
(`mach/proto/ncg/codegen.c`) enforce the invariant exactly as before; the
table now asks for a register instead of assuming one.

## 6. Proof

`tests/ncgg/lvalue-liveness.py` is the regression.  It has two parts:

* four EM shapes fed to the platform's `ncg`, with an assembly check: once a
  register has been loaded with an lvalue base, it must not be written before
  it is used as the base of a memory access.  Against the old table,
  `field-arith` fails with the listing above; against the new one all four
  pass.
* a static assertion on the table: a register that a `uses` clause may
  allocate must not be written literally in a move, stacking rule or coercion
  (the region between `MOVES` and `PATTERNS`).  Against the old table it
  reports those 43 lines; against the new one it is silent.

    $ python3 tests/ncgg/lvalue-liveness.py --staging .obj/staging
    ok   table (mach/arm/ncg/table)
    ok   field-arith
    ok   store-field
    ok   field-arith-const2
    ok   two-field-sum

Generated code for a fixed program set, old staging versus new staging (same
front end, same `.m` input, each platform's own `ncg`/`mcg`), in assembly
lines:

    platform   hello42  fib  arrays  printf  structs  hellop  hellom2  m2openarray
    linux386     same   same   same   same     same    same    same     same
    linux68k     same   same   same   same     same    same    same     same
    linuxmips    same   same   same   same     same    same    same     same
    linuxppc     same   same   same   same     same    same    same     same
    linuxarm     same   same  18/18*  same   237/238*    6/6   same     same

(`*` — differing/total lines.  Every ARM difference is a register
substitution: the values that used to live in R11 now live in R0..R3 and R11
only appears as the table's scratch.  `structs` gains one `LDR R11,[R13,#-4]`
because a parameter is reloaded instead of being kept in R11, i.e. an
allocation decision, not a change of operation.  The Modula-2 programs' own
code is identical — the fixed code is in `libmodula2.a`
(`lang/m2/libm2/confarray.c`), which is why the diff exists only there.)

Runtime: `mach/arm/tests/run.py` (hello42, hello48, fib, arrays, printf,
structs, hellop, hello.mod, m2openarray.mod) passes under `qemu-arm`, and
`tests/frontend/check.py` for linux386 and linux68k, and
`scripts/test-pascal-extensions.py`, still pass.

## 7. Recyclable rules for another backend

* Decide which registers the table writes *without* asking `ncgg` — the
  scratch registers of moves, stacking rules, coercions and of any pattern
  whose `gen` text contains a literal register.  Keep each of them out of the
  property that `uses` clauses name, and keep them in the register's ordinary
  type property so operand shapes still typecheck.
* Run the static half of `tests/ncgg/lvalue-liveness.py` against the new
  table before trusting it (`--table mach/<arch>/ncg/table`).
* Symptoms of the same mistake elsewhere: a store or load through a base that
  was fine two instructions earlier; "random" crashes in library code that
  uses open arrays, block copies, struct-by-value or string functions; code
  that works on one machine and not on another *only* because of register
  numbering.
* A table can also see this from the other side: `yields R0` (a fixed return
  register) is fine because the token *says* which register holds the value;
  writing a register as step one of two in a `gen` string without telling the
  allocator is not.