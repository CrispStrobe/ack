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
rules remain enabled. [Compact EMVM](../plat/emvm/descr) still selects
the checked EM22 EGO description by default. The opt-in profile below
allows more signed reductions.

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

## Opt-in compact EMVM profile

For programs that run on [the compact interpreter](../util/emvm/emvm.c),
native ACK can use a second [EGO description](../util/ego/descr/em22.descr)
at `-O3` or `-O4`. The [build](../util/ego/build.py) changes only
`strength_reduction.overflow_harmful` to false. The compact VM wraps
word arithmetic even under `SIM 0`. Array bounds remain significant.
Use this profile only with `-memvm`. The full interpreter can trap on
signed overflow and the driver cannot infer the intended runner from
the 2-byte word and pointer sizes.

```sh
export ACKDIR="$PWD/.obj/staging"
"$ACKDIR/bin/ack" -memvm -O3 -Q "-EGO-M$ACKDIR/share/ack/ego/emvm.descr" \
    example.c -o example.out
```

The [regression](../scripts/test-emvm-strength-reduction.py) checks
`-Q` reduction counts, exact output and exit status against independent
results, with a level-zero baseline and both profiles at levels 3 and 4.
It exercises ascending and descending loops, a signed inner sum in an
unsigned product, the sign bit and an out-of-range shift. On Linux, run
the following after building the compiler.

```sh
make util/emvm/+emvm
python3 scripts/test-emvm-strength-reduction.py --staging .obj/staging \
    --emvm .obj/util/emvm/+emvm/emvm --profile
```

`--profile` repeats each execution on a second build with GCC's undefined
behavior sanitizer and counts calls to `step()` with gcov. On Linux x86-64,
using the [b4b92e0 SDK](https://github.com/CrispStrobe/ack/commit/b4b92e0971841bd6e20e5a963c58f2b77ca5f787)
with the new description and rebuilt runners, the level-3 results were

| Program | Default dispatches | Opt-in dispatches | Default image bytes | Opt-in image bytes |
| --- | ---: | ---: | ---: | ---: |
| [50 iterations of `63 * (i + argc + 3)`](../tests/emvm/affine.c) | 1,429 | 796 | 183 | 191 |
| [C, four iterations](../tests/ego/mul.c) | 1,360 | 1,375 | 2,636 | 2,674 |
| [Pascal, four iterations](../tests/ego/mul.p) | 771 | 786 | 1,177 | 1,215 |
| [Modula-2, four iterations](../tests/ego/mul.mod) | 3,191 | 3,206 | 8,795 | 8,833 |

All four examples gained one strength reduction. The 50-iteration
example saves 633 dispatches at a cost of eight image bytes. These
counts measure EM instructions including startup and I/O. Timing and
8051 cycles remain unmeasured.

To vary the bound in the same fixtures, replace `--profile` with
`--sweep .obj/emvm-loops.json`. This runs both profiles at levels 3
and 4 and records each image's hash, size and dispatch count. On Linux
x86-64, the tested bounds were 1–8, 10, 16, 32, 50 and 64. Both levels
gave the same differences across 208 builds and 416 executions.

- With `63 * (i + argc + 3)`, the opt-in profile added four dispatches
  at one iteration and saved nine at two. The measured difference was
  `17 - 13 * iterations`, with eight additional bytes at every bound.
- In the three `tests/ego/mul.*` fixtures, the profile cost 15 extra dispatches and
  38 extra bytes at **every** tested bound, including 64. Loop length
  alone cannot predict the benefit. Keep the profile opt-in.

The seven-iteration C case prints 294. Previously the host reported
trap 38 because the full return word collided with the VM's trap codes.
Both entry procedure return and monitor call 1 now deliver the low
exit byte (38 in this case). The regression checks both paths at nine
boundaries, including 262, which must exit with 6 and no diagnostic.
An actual divide by zero still reports trap 6 and the host exits with 2.

The sanitizer also exposed a negative shift in short operand decoding
and signed host overflow in double-word arithmetic. The VM now forms
the high byte by multiplication and computes signed addition, subtraction,
multiplication and negation in unsigned arithmetic after sign extension.
The regression separately checks 32-bit operations at level zero, including
`INT32_MIN` divided by `-1` (wrapped quotient and zero remainder).
Division and remainder by zero still raise trap 6. These double-word
tests exercise the interpreter independently of EGO's word reductions.

### Keeping a direct multiply on EMVM

Operand order helps explain the different results. The C regression
uses `((void)i, 7) * (i + 3)` to keep the constant on the left. In plain
`7 * (i + 3)` the C front end moves the constant to the right. With
that ordering the default peephole optimizer can expand a single word
multiply into shifts and additions. Each extra instruction costs another
dispatch in the compact interpreter.

The optional native driver description `-memvm-mul` changes only
`MACHOPT_F` from `-m8` to `-m0`. This disables optional constant
multiply expansion in the local optimizer. The startup code, libraries
and checked EM22 EGO policy stay the same. Use the new description
independently of the wrapping EGO option above.

```sh
export ACKDIR="$PWD/.obj/staging"
"$ACKDIR/bin/ack" -memvm-mul -O3 tests/emvm/affine.c -o .obj/affine.out
python3 scripts/test-emvm-multiply.py --staging "$ACKDIR" \
    --emvm .obj/util/emvm/+emvm/emvm --sweep .obj/emvm-multiply.json
```

The table gives dispatches and image bytes for two 50-iteration C loops
at level 3. Both use the unsigned accumulator and masked return value
in [affine.c](../tests/emvm/affine.c).

| Product | Default | Direct multiply | Wrapping EGO |
| --- | ---: | ---: | ---: |
| `7 * (i + 3)` | 1,329 / 181 | 779 / 149 | 781 / 155 |
| `63 * (i + argc + 3)` | 1,429 / 183 | 879 / 153 | 796 / 191 |

The [sweep](../scripts/test-emvm-multiply.py) varies the index, factor,
bound (1, 4, 16, 50 or 64) and level (3 or 4). All 100 cases for
3, 7, 15, 63 and 127 took fewer dispatches and produced smaller images
with direct multiplication than with the default. For 8 and 64 all 40
images matched the default byte for byte. The forced left operand also
gave identical images at both levels. The short CI test covers 7 and 8
at 50 iterations. A separate signed overflow case at levels 0 through 4
checks that the direct image still triggers integer overflow in the full
interpreter and yields the wrapped result in EMVM.

For the second loop the wrapping profile saves another 83 dispatches
at a cost of 38 bytes compared to direct multiplication. The choice
depends on the expression and the size budget. The default stays unchanged.
These measurements cover interpreter dispatches on Linux x86-64.
Hardware timings remain open.

### Comparing whole programs on the compact VM

The [workload test](../scripts/test-emvm-workloads.py) measures four
programs with different uses of multiplication. A [rolling hash](../tests/emvm/workloads/hash.c)
depends on the previous value. A [raster scan](../tests/emvm/workloads/raster.c)
uses a fixed stride. A [Pascal filter](../tests/emvm/workloads/filter.p)
combines three successive samples, and a [Modula-2 conversion](../tests/emvm/workloads/temps.mod)
scales a loop counter. Their respective expected outputs are 256, 32522,
9080 and 27952, each followed by a newline.

On Linux with GCC and gcov, run the following after building the same
compact runner as above.

```sh
python3 scripts/test-emvm-workloads.py --staging "$ACKDIR" \
    --emvm .obj/util/emvm/+emvm/emvm --output .obj/emvm-workloads.json
```

Each program has a default level-zero baseline. At levels 3 and 4 the
test tries the default, direct multiplication, wrapping EGO and both
options together. Compare the image sizes and dispatch counts with the
per-run median CPU time for the same source and optimization level.
Identical images may still have slightly different timings. No timing
threshold affects CI. The default compiler policy stays unchanged.

The ordinary runner and a separate gcov build with fatal UBSan check
the output and exit status. The [timing host](../tests/emvm/time-batch.c)
uses the same VM core compiled with GCC at `-O2` without instrumentation.
Each of 12 rounds rotates the order of the profiles. A fresh process
loads the image and warms up once, then measures 64 calls with the
process CPU clock. The interval includes VM initialization, program
execution and checking the captured output and exit status on each call.
It excludes process startup and reading the image from disk. Keep the
raw batch times alongside the medians. These are host CPU measurements,
with no inference about 8051 cycle counts.
