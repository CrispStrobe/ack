# Loop arithmetic in EGO

## Observed failures

The Linux SDK at [a385fb53](https://github.com/CrispStrobe/ack/commit/a385fb53475934ea30a341c9b67420ff4e56c417)
produces the following results with the full EM interpreter. Run the
[regression](../scripts/test-ego-strength-reduction.py) with
`python3 scripts/test-ego-strength-reduction.py --staging .obj/staging`
after building the compiler and interpreter.

- In C, Pascal and Modula-2, sum `7 * (i + 3)` over `i = 0..3`. The
  [C fixture](../tests/ego/mul.c) uses a comma expression to retain operand
  order. EM22 and EM44 print 126 at levels 0 through 2 but 102 at levels
  3 and 4. EGO initializes the product to 21 and adds 3 instead of 7.
- With `SIM 0` enabling overflow checks, shifting an unsigned induction
  variable left by 14 on EM22 or 30 on EM44 introduces a signed overflow
  trap. A signed operation can also trap on the final unused update.
  GCC's undefined behavior sanitizer reports a signed host shift for
  the EM44 distance 31.
- Even when EGO retains a signed multiply, the optional compact optimizer
  expansion into unsigned shifts and additions can lose a required trap
  at levels 1 through 4.
- On EM44, decrementing by 65537 and shifting by two, then shifting back,
  should print 131074, 65537 and 0. Reading a wide constant as a short
  yields 131074, 131073 and 131072 at level 3.

## Rules and trade-offs

The [strength reducer](../util/ego/sr/sr_reduce.c) obtains the left multiplier
from just before the entire matched expression. It forms increments modulo
the 16- or 32-bit target word using unsigned arithmetic, then emits a signed
`LOC` immediate and `ADU`. It leaves out-of-range shifts and unsupported
widths alone. [Step matching](../util/ego/sr/sr_iv.c) accepts only short
constants in the patterns that read a short.

Where the target descriptor declares overflow significant, the reducer
keeps signed shifts, signed products and potentially trapping inner
arithmetic in the loop. This can forgo an optimization even when a particular
program masks overflow. The EM22, EM24 and EM44 driver descriptors also
disable the optional generic constant-multiply expansion in both compact
optimizer passes. This affects unsigned multiplies too. Ordinary pattern
rules remain enabled. Hardware target and compact EMVM driver flags are
unchanged. [Compact EMVM](../plat/emvm/descr) shares the checked EM22
EGO description. It can therefore lose some signed reductions even
though its runtime wraps. Its performance has not been qualified here.

The i51 backend shares the same wrapping add, multiply and left shift
for signed and unsigned words in both [direct code](../mach/i51/be/be.c)
and [register code](../mach/i51/be/ra.h). Its [EGO descriptor](../util/ego/descr/i51.descr)
therefore allows non-trapping word reductions. The array bounds setting
is independent. On STC12, treating signed word operations as checked
lost all four reductions in [bug 203](../tests/plat/bugs/bug-203-ego-sr,c,-O3,.c)
and raised the emulator count from 2176 to 3200 cycles. The corrected
descriptor restores the original 956-byte image and all four reductions.

The regression exercises the default checked descriptors, and explicitly
requests non-trapping EGO semantics on a private copy for small, safe
signed inputs. It checks the optimizer's actual reduction count as well
as output, exit status and overflow traps. It covers EM22, EM24 and EM44
on native ACK. It does not establish general trap preservation for every
peephole rule, a performance result, or cross-host identity.
