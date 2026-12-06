# NOTES-WIDE: the 64-bit model (PLAN P2-3) working log

Branch `feat/wide-model-design` in `/Users/christianstrobele/code/local/ack-wide`.
Every command below was run in this worktree; outputs are copied verbatim.

## M1 — read what exists

### M1-1 build

```
$ mkdir -p .obj/nat/tmp && sed 's/^PLATS = all$/PLATS = em44 linux386 cpm/' Makefile > .obj/nat/Makefile
$ TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
    gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging \
          LUA=lua NINJA='ninja -j3' AB_SANDBOX=no +compiler
```

Result (background, ~25 min wall time with load averages 48-113):

```
$ ls .obj/nat/staging/bin | tr '\n' ' '
aal ack aelflod anm ashow asize aslod astrip
$ ls .obj/nat/staging/lib/ack | tr '\n' ' '
cpm cpp.ansi ego em_a68s44 em_a68s44.out em_a68s_init44 em_ass em_bem em_cemcom.ansi
em_decode em_ego em_encode em_int em_led em_m2 em_occam em_opt em_opt2 em_pc f2c linux386
```

`em_ass` and `em_int` exist, so every probe below used the staged tools
directly. No source file was modified to get this build.

### M1-2 the stack the inventory was read from

Inventory and citations: `doc/WIDE-MODEL-STAGES.md` (committed with this
milestone). Files actually opened, not inferred: `PLAN.md` (P2-3, P0-5),
`doc/SHARED-TOOLCHAIN-ROADMAP.md` (W64-1..W64-4), `doc/TARGET-DATA-MODELS.md`,
`doc/EM64-VALUES-2026-12-03.md`, `doc/EM64-UNSIGNED-CONVERSIONS.md`,
`doc/W64-EM-TRANSPORT-2026-12-03.md`, `h/em_table`, `h/em_table.doc`,
`h/out.h`, `h/as_spec.h`, `plat/em44/descr`, `plat/em24/descr`,
`plat/linux386/descr`, `lib/descr/fe`, `lang/cem/cemcom.ansi/{main.c,
options.c,arith.c,ch3bin.c,blocks.c,sizes.h,BigPars}`,
`lang/cem/libcc.ansi/headers/{stdint.h,setjmp.h}`,
`lang/cem/libcc.ansi/sys/malloc/*`, `lang/pc/libpc/wri.c`,
`util/int/{read.c,global.h,global.c,do_conv.c,do_intar.c,do_comp.c}`,
`util/ass/{ass00.h,assci.c,assrl.c}`, `util/led/{relocate.c,memory.h}`,
`util/ego/share/go.c`, `util/ego/descr/em44.descr`, `util/ncgg/{subr.c,var.c}`,
`util/opt/cleanup.c`, `modules/src/object/rd_int4.c`, `util/amisc/aelflod.c`,
`plat/osx/cvmach/cvmach.c`, `scripts/test-native-numerics.py`,
`tests/wide-integers/{README.md,em64-cuu.py,em64-values.py}`.

### M1-3 assembler: 8-byte constants and initializers are accepted today

`em_ass` consumed the compact form produced by `em_encode`:

```
$ printf ' mes 2,4,4\n exp $main\nx\n con -9223372036854775808I8\n pro $main,0\n ret 0\n end 0\n' > s.e
$ .obj/nat/staging/lib/ack/em_encode < s.e > s.k && \
  .obj/nat/staging/lib/ack/em_ass -sx -o s.out s.k ; echo $?
0
```

Same result for `con 4294967295U4`, `con 1I8`, `con 4294967295U8`,
`rom 1U1,2U1` and for the code operand `ldc 1234567890123456789`:

```
ldc big: assembled OK
```

So the "Size of initializer exceeds loader capability" refusal recorded in
`doc/W64-EM-TRANSPORT-2026-12-03.md` (measured on predecessor `4a8ea8ca`)
does not reproduce at this branch base. This is an assembler-only statement:
nothing here says the interpreter executes every 8-byte operation.

### M1-4 C frontend on em44: `long long` is off by default, on with `-Vq8.4`

```
$ ACKDIR=$S $S/bin/ack -mem44 ll.c -o ll.out
"ll.c", line 4: no long long for this machine
$ ACKDIR=$S $S/bin/ack -mem44 -Vq8.4 ll2.c -o ll2.out ; echo $?
0
$ $S/lib/ack/em_int ll2.out ; echo $?
0
```

`ll2.c` is a 64-bit literal plus `a = a + 1` and an equality test against
`1234567890123456790LL`; it returns 0, so 8-byte constants, `ldc`, `adi 8`
and `cmi 8` execute on em44 today with a 4-byte pointer model (`mes 2,4,4`).

### M1-5 measured gaps on the same path (things the slice must avoid)

```
d.c:  long long a = ...; (int)(a / 3)
  em_int: trap "Illegal odd or zero argument" ... INR = 15

s.c:  long long a = ...; (int)((a >> 3) & 1)          (EM: loc 3 / sri 8 /
  em_int: trap "Illegal instruction" ... INR = 20      and 8 / loc 8 / loc 4 / cii)

p.c:  printf("%lld\n", a)
  stdout: ld
```

The `cii` trap is the one that fires, not the shift: `util/int/do_conv.c:22-62`
implements `CII` for widths 1, 2 and 4 only, so `8 -> 4` falls into
`default: wtrap(WILLCONV, EILLINS)`. `DVI`/`RMI` have no 8-byte case at all
(`util/int/do_intar.c:87-105`), and the em44 `printf` does not know the `ll`
length modifier. These are W64-1 items, not wide-model items; they matter
here because they limit what a 64-bit-value demo can claim.

## M2 — the smallest model (proposal: `doc/WIDE-MODEL-PROPOSAL.md`)

Measurements that the proposal rests on, all run in this worktree:

```
$ for d in util/led util/ass util/int util/ncgg util/opt util/amisc; do
    echo "$d $(cat $d/*.c $d/*.h $d/*.y 2>/dev/null | wc -l)"; done
util/led 5734
util/ass 5383
util/int 13199
util/ncgg 5071
util/opt 4796
util/amisc 2325
$ echo "ego $(cat $(find util/ego -name '*.c' -o -name '*.h' -o -name '*.y') | wc -l)"
ego 25648
$ echo "plats $(ls -d plat/*/ | wc -l) / mach as $(ls -d mach/*/as | wc -l) / mach ncg $(ls -d mach/*/ncg | wc -l)"
plats 29 / mach as 22 / mach ncg 12
$ grep -rln '#include <out.h>\|#include "out.h"' --include=*.c --include=*.h . | grep -v .obj | wc -l
81
```

The `w=2,p=4` precedent is not an argument, it is shipped code:
`plat/em24/descr` and `plat/minix68k/descr` set `w=2 p=4`,
`util/ego/share/go.c:44-46` accepts `ps == 2*ws`, and
`util/ego/ra/ra_xform.c:94-115` has the two-word pointer branch. `4/8` is the
same relationship one step up, which is why the proposal picks it over a
`w=8` model.

The LLP64 blocker is a one-line read of the frontend:

```
$ sed -n '232,241p' lang/cem/cemcom.ansi/main.c
	if ((int)pointer_size == (int)int_size)
		pa_type = int_type;
	else if ((int)pointer_size == (int)long_size)
		pa_type = long_type;
	else
		fatal("pointer size incompatible with any integral size");

	if ((int)int_size != (int)word_size)
		fatal("int_size and word_size are not equal");
```

Windows x64 (`int` 4, `long` 4, pointer 8) matches neither branch, so a
win64 descriptor cannot be expressed until `pa_type` may be `lnglng`.

Per-stage estimates in the proposal are labelled *(estimate)*; the only
measured inputs to them are the LOC counts above and the 22 existing
assemblers (none of which emits `RELO8`, which is why the new relocation
kind needs no change to any of them).
