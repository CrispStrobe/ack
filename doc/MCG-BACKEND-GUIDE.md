# Writing an `mcg` backend

This guide describes ACK's maintained code-generator generator, `mcg`, well
enough to start a new CPU backend without reading every source file. It is
based on the two live users, `mach/powerpc/mcg` and `mach/mips/mcg`, and on
the platform directories that ship them (`plat/linuxppc`, `plat/linuxmips`).

Everything below cites the file it was read from. Where the code and the
comments disagree, the code wins and the disagreement is noted.

## 1. What `mcg` is

`mcg` is a one-architecture-per-directory backend: one *table* describing
instruction selection, and one *platform.c* describing everything the code
generator cannot abstract (registers, frame layout, moves). The generic
machinery lives in `mach/proto/mcg` (27 `.c` files, ~4,900 lines) and is
shared by every arch; `util/mcgg` is the table compiler (a heavily extended
iburg, see `util/mcgg/README`).

    mach/proto/mcg/          generic passes, IR, register allocator, hopper
    util/mcgg/               gram.y (table grammar), ircodes.sh + ir.dat (IR),
                             iburg.c (table compiler and code generator runtime)
    mach/<arch>/mcg/table    instruction selection rules  (cpp + mcgg input)
    mach/<arch>/mcg/platform.c  frame layout, register moves, label mangling
    mach/<arch>/as/          assembler (instruction encoding tables)
    mach/<arch>/top/table    peephole/asm optimiser rules (optional)
    mach/<arch>/libem/       EM-level runtime helpers in the arch's assembly

Input is EM (the `.m` in `.m.g`), output is assembly text for `as`. `mcg` is
reached through the platform descriptor's `be` rule, and it is required to
*read* EM, not to write assembler macro magic:

    # plat/linuxmips/descr
    name be
        from .m.g
        to .s
        program {EM}/lib/ack/{PLATFORM}/mcg
        mapflag -gdb GF=-gdb
        args {GF?} <
        stdout
        need .e
    end

`need .e` declares that this step consumes EM; the driver will run the
front end first. The binary itself is installed by the platform's
`build.py`:

    # plat/linuxmips/build.py
    build_as(name="as", arch="mips", deps=["mach/mips/as+lib"])
    build_mcg(name="mcg", arch="mips")
    build_top(name="top", arch="mips")
    ...
    "$(PLATDEP)/linuxmips/mcg$(EXT)": ".+mcg",

`build_mcg` (`mach/proto/mcg/build.py`) compiles the table with
`util/mcgg` and links the generic sources plus `mach/<arch>/mcg/platform.c`
into one program. A new backend therefore needs exactly two source files.

`plat/linuxppc` is the counter-example: it still ships `ncg`
(`build_ncg(name="ncg", arch="powerpc")`), so `mach/powerpc/mcg` exists but
is not what `plat/linuxppc/descr` runs. The one platform that actually runs
mcg today is `plat/linuxmips`; `plat/qemuppc/descr` also points at `mcg`.

## 2. The pipeline

For a `.c` file on `linuxmips`:

    cpp -> cem (C front end) -> .m (EM)
        -> mcg                     .m -> .s
        -> top                     .s -> .so (optional peephole pass)
        -> as                      .s -> .o (ACK a.out object, relocations)
        -> em_led                  .o + lib*.a + boot.o -> .out
        -> aelflod -m8 ... .out -> ELF -> .exe

`mcg` itself (`mach/proto/mcg/main.c`) opens the EM file, prints the four
section directives up front, parses all EM (data included), and only then
compiles each procedure:

    fprintf(outputfile, ".sect .text\n.sect .rom\n.sect .data\n.sect .bss\n");
    parse_em();
    symbol_walk(find_procedures_cb, NULL);

Passes per procedure, in order (`mach/proto/mcg/procedure.c:179`):

    pass_group_irs            group EM into IR trees
    pass_eliminate_trivial_blocks
    pass_remove_dead_blocks
    pass_split_critical_edges
    pass_wire_up_return_values
    pass_convert_stack_ops    EM's stack now becomes explicit PUSH/POP
    pass_lower_pushes         only if MCGG_OPTION_LOWER_PUSHES_TO_LOADS_AND_STORES
    pass_convert_locals_to_ssa
    pass_remove_dead_phis
    pass_infer_types
    pass_instruction_selector  burm_* : table rules pick the machine ops
    pass_find_phi_congruence_groups
    pass_live_vreg_analysis
    pass_register_allocator
    pass_add_prologue_epilogue -> platform_calculate_offsets/prologue/epilogue
    emit_procedure            hops -> text, labels via platform_label()

`-d <chars>` turns on tracing per pass (`tracef` in `main.c`), `-C`/`-D`
write CFG and dominance graphs as Graphviz. That is the practical debugging
route for a new table; the pass letters are documented inline in
`procedure.c` (`print_blocks('1')` … `print_hops('9')`).

## 3. The table language

The grammar is `util/mcgg/gram.y`; the table is run through the C
preprocessor first (`util/mcgg/build.py`), so `#define`, `#if`, comments and
`/* ... */` all work, and both live tables use `#define` macros to shorten
rules.

A table is three sections:

    REGISTERS ... DECLARATIONS ... PATTERNS ...

### 3.1 REGISTERS

    r12    int volatile;
    r3     int volatile iret;
    f3     float volatile fret;
    r3r4   named("r3", "r4") aliases(r3, r4) long volatile lret;
    cr0    cr;

* `int`, `float`, `long`, `double` are the four built-in classes
  (`iburg.c`, `makeregattr("int")` etc.). A register must carry at least one
  of them to be copyable/spillable; `long` and `double` mean "two words".
* `named("a","b")` gives the assembler spelling when the value occupies two
  registers; `aliases(...)` declares the overlapping one-word registers so
  the allocator can reuse them (`addregaliases`).
* Any other identifier becomes a free-form class tag (`volatile`, `iret`,
  `lret`, `fret`, `dret`, `cr`) which patterns can then require, e.g.
  `(iret)reg`, `(cr)cr`. `volatile` is special-cased by the allocator and by
  the `corrupted(volatile)` constraint.
* Declaration order matters: the allocator scans `hregs` in table order and
  takes the first legal register (`find_new_home_for_evicted_register`,
  `pass_registerallocator.c`). Both live tables list volatile registers
  first, then callee-saved ones from the highest number down, with a comment
  saying exactly that.

### 3.2 DECLARATIONS

    cr;                 /* a non-terminal whose values live in a register class */
    ubyteX;             /* "bottom 8 bits valid, rest undefined" */
    ubyte0;             /* "bottom 8 bits valid, rest zero" */
    address fragment;   /* a fragment: no instruction, just an addressing mode */

`name fragment;` declares a non-terminal whose rules emit no code of their
own (used for `address` in both tables). Everything else is a normal
non-terminal that must be defined by rules.

### 3.3 PATTERNS

A rule is `out = pattern [when pred] [with constraint] [cost n] [emit "..."]`,
or a bare non-terminal definition (`JUMP(addr:BLOCK.I) emit "b $addr"`).

    out:(int)reg = ADD.I(left:(int)reg, right:CONST.I)
        when signed_constant(%right, 16)
        emit "addi %out, %left, $right"
        cost 4;

    STORE.I(addr:address, value:(int)reg)
        emit "stw %value, %addr"
        cost 4;

Pieces of the syntax:

| Form | Meaning |
| --- | --- |
| `OP.I`, `OP.F`, `OP.L`, `OP.D` | IR terminal with a type suffix (`ir.dat`) |
| `out:(int)reg = ...` | left-hand side: the result and the register class it must land in |
| `name:Class` | binds a child and requires an attribute (a register class or a declaration) |
| `LABEL.I`, `BLOCK.I`, `CONST.I` | terminals produced from EM labels, basic blocks and constants |
| `PAIR(a, b)` | the one pattern pair the EM stack convention needs (`PAIR(BLOCK.I, BLOCK.I)`) |
| `when pred(a, b)` | constant/range predicates for immediate forms |
| `prefers pred` | soft preference between otherwise equal rules |
| `with %out == %in` | register constraint: result must equal input |
| `with preserved(%in)`, `with corrupted(volatile)` | what the emitted code destroys |
| `cost n` | iburg cost (roughly cycles); lower is chosen |
| `emit "text"` | one assembler line; `%x` names, `$x` literal, `%xH`/`%x.0` register |

Available predicates are `signed_constant`, `unsigned_constant`,
`specific_constant`, `constant_within_inclusive_range`
(`mach/proto/mcg/predicates.c`); a table can add more by declaring and
defining `burm_predicate_<name>` and calling it from a rule.

`emit` substitutions come from the *insel* stream built by `hop_add_insel`
(`mach/proto/mcg/hop.c`): `%d`/`%s` C arguments, `%H` a hardware register,
`%S`/`%A`/`%L` frame offsets (see §5), `%V` a virtual register. With the
numeric prefix (`%0H`, `%1H`) you get the low/high word of a two-word
register, which is how the powerpc table builds 64-bit operations. The
assembler pseudo-ops that appear in `emit` strings (`li`, `li32`, `la`) are
*not* mcg features: they are macros or special productions in the arch's own
`as` (`mach/powerpc/as/mach3.c`, `mach4.c`).

### 3.4 IR terminals

`util/mcgg/ir.dat` is the authoritative list (compiled by `ircodes.sh` into
`ircodes-dyn.h`, and every backend sees the same nodes). Groups:

* terminals: `CONST`, `REG`, `NOP`, `LABEL`, `BLOCK`, `PAIR`, `ANY`, `LOCAL`,
  `PHI`
* stack: `PUSH`, `POP`
* memory: `LOAD`, `LOADB`, `LOADH`, `STORE`, `STOREB`, `STOREH`
* arithmetic: `ADD SUB MUL DIV DIVU MOD MODU NEG` plus `AND OR EOR NOT ASL
  ASR LSL LSR` and the `F` variants
* conversions: `COPYI/COPYF/COPYL/COPYD` (bit pattern), `FROMUI/FROMSI/...`
  (value), `EXTENDB/EXTENDH/TRUNCATEB/TRUNCATEH`
* comparisons: `COMPARESI/SL/UI/UL/F/D` returning a tristate, then
  `IFEQ/IFLT/IFLE`
* procedures: `CALL`, `GETRET`, `SETRET`
* control: `JUMP`, `FARJUMP`, `CJUMPEQ`, `CJUMPLT`, `CJUMPLE`, `RET`
* special: `STACKADJUST`, `GETFP`, `SETFP`, `GETSP`, `SETSP`, `CHAINFP`,
  `FPTOAB`, `FPTOLB`

The type suffix selects one of the five encodings (`ir_to_esn` in
`util/mcgg/mcgg.h`); a table only needs rules for the suffixes it supports,
but a missing rule is a hard error at compile time, not a fallback. That is
the main reason a new backend is a table *and* a list of runtime helpers:
`DIV.I` on a CPU without a divide instruction must be a rule that calls a
helper, not an absent rule.

## 4. Register classes in practice

The powerpc table shows the intended pattern:

* one-word integer registers `r3..r12` volatile and `r13..r31` preserved,
  plus `r3` tagged `iret` (integer return register);
* two-word views `r13r14 ... r29r30`, `named("r13","r14") aliases(r13,r14)
  long`, so a 64-bit value can be allocated as a pair;
* `f0..f31` floats, `d0..d31` their double views (`named("f0")`,
  `aliases(f0)`), so the allocator can copy between them;
* one condition register `cr0` with a private class `cr`.

mips does the same with `r0`-style names and an `at` scratch register, and
tags `at`/`r8` in `platform.c` comments as reserved for prologue/epilogue
use. The `iret`/`lret`/`fret`/`dret` tags are only meaningful because
`SETRET.I(in:(iret)reg)`/`SETRET.L(in:(lret)reg)` patterns require them.

## 5. Calling convention and frame layout

EM fixes the convention, not the ISA:

* the caller pushes arguments on the stack in order, then `CALL`;
* the callee reads them at positive offsets from its frame pointer;
* `SETRET` moves the result into the return register (EM52);
* the callee restores the stack on `RET`.

`mcg` implements that with a frame pointer and four named stack bases, defined
in `procedure.h` and documented at the top of both `platform.c` files:

    |   ...params...        <- ab  = fp + fp_to_ab
    |   old FR, old FP      <- fp  = fp + fp_to_lb (0)
    |   locals              |
    |   spills              <- sb  = fp + fp_to_sb   (negative)
    |   saved registers     |
    |   scratch             <- sp  = fp + fp_to_rb   (most negative)

`st` indexes up, `lb` indexes down. The backend fills in the five offsets in
`platform_calculate_offsets()`; the powerpc version is the template:

    current_proc->fp_to_ab = 8;                       /* saved fr, fp */
    current_proc->fp_to_lb = 0;
    current_proc->fp_to_sb = -(locals_size + spills_size);
    current_proc->fp_to_rb = fp_to_sb - saved_size;

`saved_size` is computed there too, by walking `current_proc->usedregs`:
callers append every non-stacked register the allocator really used
(`pass_prologueepilogue.c`), and the platform decides which of those are
callee-saved (powerpc: everything without `volatile`, long/double first so
the alignment comes out right).

The five hooks a new backend must implement (`mcg.h:124`):

| Function | Contract |
| --- | --- |
| `platform_calculate_offsets()` | compute `fp_to_*` and `saved_size`; may record a save list |
| `platform_prologue()` | return a hop for the entry block: allocate the frame, save `lr`/`fp`, save callee-saved registers, set `fp` |
| `platform_epilogue()` | reload saved registers, restore `sp`/`fp`, return |
| `platform_move(bb, vreg, src, dest)` | materialise one move, including register<->stack and class changes; may not use `fatal` for anything the allocator can legitimately ask for |
| `platform_swap(bb, src, dest)` | swap two registers of the same class |
| `platform_label(name)` | mangle global labels (`"_%s"` in both live backends; names starting with `.` are internal and left alone) |

`platform_move` is the one that needs care: it has to handle
"same class, register to register", "same class, spill to frame" and
"different class" (powerpc round-trips through the stack for the last case).
The frame slot of a spilled register is `%S(fp)`, which the backend writes
with the `hop_add_insel(hop, "stw %H, %S(fp) ! %H", src, dest, dest)` form;
`%S` renders `fp_to_sb + offset`.

`em_mes` message 11 (`save_all_registers`) asks for a frame in which every
register is preserved — stack-copy coroutines restore one frame through
another procedure's epilogue. `platform_calculate_offsets` must therefore
work off `usedregs` (which the generic pass rewrites to the full register
list in that case) rather than off what the body happened to touch.

## 6. Helper calls

Anything the table cannot select becomes a call into `mach/<arch>/libem`,
which is EM-level assembly: arguments on the stack, result on the stack,
following the same EM convention as compiled code. The powerpc table shows
the pattern:

    out:(iret)reg = FROMSF.I(in:(dret)reg)
        with corrupted(volatile)
        emit "bl .fromf2i"
        cost 4;

    out:(int)reg = FROMSD.I(in:(double)reg)
        with preserved(%in)
        emit "fctiwz %in, %in"
        emit "stfdu %in, -8(sp)"
        emit "lwz %out, 4(sp)"
        emit "addi sp, sp, 8"
        cost 16;

Helpers are ordinary `.s` files in `mach/powerpc/libem` (`cif8.s`,
`cuf8.s`, `cfi8.s`, `cfu8.s`, `fef8.s`, `fif8.s`, `dus4.s`, `lar4.s`,
`compareul.s`, …), archived into `libem.a` by
`mach/powerpc/libem/build.py` and linked by the `led` rule of the platform
descriptor. Two rules of thumb from those files:

* helpers use the same scratch/argument registers as compiled code would, and
  they are called with the EM stack, not a private ABI;
* if a helper needs to corrupt volatile registers, say so in the table with
  `with corrupted(volatile)`, otherwise the allocator will keep a value
  across the call and the result will be silently wrong.

Note that `mach/powerpc/mcg/table` also refers to `.fromf2i`, `.fromf2l`,
`.fromui2f`, `.fromul2f`, `li32` — the first four have no implementation
anywhere in the tree (`grep -r fromf2i` finds only the table), so those
rules are dead. When porting the table, port the pattern but implement the
helper.

## 7. Adding a relocation kind

Relocation kinds are a number in the object header, `h/out.h`:

    #define RELSZ   0x0fff   /* relocation length */
    #define RELO1        1   /* 1 byte  */
    #define RELO2        2   /* 2 bytes */
    #define RELO4        3   /* 4 bytes */
    #define RELOPPC      4   /* PowerPC 26-bit address */
    #define RELOPPC_LIS  5   /* PowerPC lis */
    #define RELOVC4      6   /* VideoCore IV address in 32-bit instruction */
    #define RELOMIPS     7   /* MIPS */
    #define RELO2HI      8   /* high 2 bytes of word */
    #define RELO2HISAD   9   /* high 2 bytes of word, sign adjusted */
    #define RELO8051A   10   /* 8051 AJMP/ACALL, 11 bits + page check */
    #define RELPC   0x2000   /* pc relative */
    #define RELBR   0x4000   /* high order byte lowest address */
    #define RELWR   0x8000   /* high order word lowest address */

An arch-specific kind is a *packing*: the bits of the instruction that hold
the value, and how to sign-extend them on the way back. `RELO8051A` is the
most recent worked example and the shortest to copy:

1. add the constant to `h/out.h` (and keep `RELSZ` the mask for the low
   nibble);
2. `util/led/relocate.c`: teach `getvalu()` to read it back out of the
   instruction bytes and `putvalu()`/`write4()` to write it;
3. if the encoding is pc-relative. nothing to do beyond including `RELPC`
   in the type; led subtracts the referencing section's base;
4. if the encoding imposes an extra rule (the 8051's 2 KB page), add the
   check where `RELO8051A` is checked: once when reconstructing the value
   (the page comes from the instruction's own address) and once after
   relocation, where `fatal("... outside its 2 KB page")` fires unless
   `RFLAG` suppresses it;
5. assembler side: emit the value with `newrelo(...)`/`relonami` — see
   `mach/mips/as/mach5.c` (`mips_small_relo`, which falls back from
   `RELO2HI` to a same-section relative fixup) and
   `mach/powerpc/as/mach5.c`;
6. test with a two-module link whose exact bytes are checked with
   `objdump`/`llvm-readobj`, per the T-S3 gate in `PLAN.md`.

`RELO2` and `RELO4` already cover "a halfword/word in the instruction
stream", `RELO2HI`/`RELO2HISAD` cover split immediates, and `RELPC` turns any
of them pc-relative, so a new kind is only needed when the value does not sit
in a contiguous, aligned field.

## 8. What else a backend needs from the platform

`mach/proto/mcg/data.c` emits the data sections that `parse_em` queued:
`.data`/`.rom`/`.bss`, `data_int`, `data_float`, `data_block`,
`data_offset`, `data_bss`. Those become the assembler directives of the
arch's `as` (`.word`, `.byte`, `!float`, `.space`, …), so a new backend must
either match an existing `as` or extend its directive set.

The platform directory (`plat/<x>`) supplies, at minimum:

* `descr` — the `be`, `as`, `led`, `cv` step definitions, word sizes
  (`w`, `s`, `l`, `d`, `x`, `p`) and `ARCH` (used for `.descr` lookup);
* `boot.s` — the C run-time entry that builds ACK's `argc/argv/envp` frame
  and calls `__m_a_i_n`, plus `_errno`, `.trppc`, `.ignmask`;
* `libsys/` — `__syscall` and console/exit for the OS or bare board;
* `build.py` — `build_as`, `build_mcg`, `build_top`, `build_plat_libs`,
  `ackcfile(boot)`, and the `export(...)` that installs them;
* `include/` for the C headers the front end needs.

## 9. Checklist for a new backend

1. `mach/<arch>/mcg/table` — copy `mach/mips/mcg/table` (it is the smaller
   of the two and uses fewer exotic features) or `powerpc` if the machine has
   a condition-code register and a two-word accumulator. Start with:
   `PAIR`, `PUSH/POP`, `SETRET`, `STACKADJUST`, `GETFP/SETFP`, `GETSP/SETSP`,
   `CHAINFP`, `FPTOAB/FPTOLB`, `ANY`, `COPY*`, `LOCAL`, `address`, `JUMP`,
   `FARJUMP`, `CJUMP*`, `CALL`, `COMPARES*`, `IFEQ/IFLT/IFLE`, `LOAD*`,
   `STORE*`, the `ALU` group, and `CONST`.
2. `mach/<arch>/mcg/platform.c` — the six hooks of §5, with the frame picture
   copied into the comment at the top so the next person does not have to
   reverse-engineer it.
3. `mach/<arch>/as` — instruction tables (`instructions.dat` +
   `mktables.lua` for mips, hand-written `mach*.c` for powerpc), the
   relocation emitters, and the width/endianness/alignment defines in
   `mach0.c` (`ADDR_T`, `ALIGNWORD`, `FIXUPFLAGS`, `BYTES_REVERSED`,
   `WORDS_REVERSED`).
4. `mach/<arch>/libem` — one `.s` per helper the table calls (`and.s`,
   `ior.s`, `xor.s`, `com.s`, `inn.s`, `zer.s`, `set.s`, `sar4.s`, `aar4.s`,
   `lar4.s`, `los4.s`, `sts4.s`, `dus4.s`, `csa.s`, `csb.s`, `cms.s`,
   `exg.s`, `rck.s`, `trp.s`, `bls4.s`, `compareul.s`, plus the float
   conversions), modelled on `mach/mips/libem`.
5. `mach/<arch>/libend` — `end.s` and friends.
6. `mach/<arch>/top/table` if the assembler has no peephole of its own;
   otherwise omit `asopt` from the descriptor (mcg output is already
   "reasonable" but `addi sp, sp, N; addi sp, sp, -N` pairs survive).
7. `plat/<x>/build.py` — `build_as`, `build_mcg(name="mcg", arch="<arch>")`,
   `build_top`, `build_plat_libs`, `ackcfile(boot)`, exports.
8. `plat/<x>/descr` — `be` runs `mcg`, `as` runs `as - -o > <`, `led` lists
   `boot.o`, `libem.a`, `libsys.a`, `libend.a`; word sizes; `ALIGN`.
9. `plat/<x>/boot.s`, `libsys/`, `include/`.
10. Add the platform to `PLATS` (or let `PLATS = all` pick it up: the list
    is `glob("*/build.py", root_dir="plat")`, `build.py:9`) and to
    `build_plat_libs`'s language switches in `plat/build.py`.
11. Bring up with a `return 42` program, then `int main(void){return 6*7;}`,
    then the shared fixtures — an empty successful link proves nothing.

## 10. Gotchas seen in the two live backends

* **A missing table rule is not a fallback.** When no rule matches the
  selector prints the IR tree and
  `burm_panic_cannot_match` (`pass_instructionselection.c:29`) exits; the
  table must cover every IR node the front end can produce for the language
  set you claim.
* **Type suffixes are separate rules.** `.I` rules do not serve `.L`, and
  the two-word classes need `named`/`aliases` or the allocator cannot copy
  or split them.
* **`%S` is an offset, not an address.** It is `fp_to_sb + slot`; the arch
  prints it as `%S(fp)`. A target whose load/store offsets are narrower than
  the frame (mips: ±32 KiB) has to materialise big frames into a scratch
  register — see `add_fp_access`/`add_fp_double_*` in
  `mach/mips/mcg/platform.c`, which is the pattern to copy for Thumb's
  5-bit word-scaled offsets.
* **The prologue writes `!` comment lines** with the computed frame sizes
  (`hop_add_insel(hop, "! locals_size = %d", ...)`); they are cheap and they
  are the first thing to look at when a frame is wrong.
* **Stack alignment.** The `long`/`double` save ordering in
  `platform_calculate_offsets` exists to keep 8-byte slots aligned; on a
  target with an 8-byte requirement per the ABI (ARM AAPCS: 8 bytes at
  public interfaces) the frame size must be rounded too.
* **`platform_label` must not mangle internal labels.** Both backends keep
  leading-dot names verbatim, which is also what the assembler needs for
  local labels (`1f`/`2b`-style numeric labels are separate and handled by
  `as`).
