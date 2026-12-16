# Full EM floating-source conversions

[Integer-to-floating conversions](EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md)
have a separate qualification. CFF and [CFI/CFU](EM-FLOAT-INTEGER-CONVERSIONS.md)
are qualified on the classic EM22, EM24 and EM44 models. CFI/CFU is
integrated in [#371](https://github.com/CrispStrobe/ack/pull/371) at
`2efed95d`, with all 15 required public steps from run
`49227404325` recorded as `success`. The separate
[qualification record](audit/2026-12-14/em-float-int-qualification.md)
distinguishes native EM24 execution from public API refusal. These
increments do not change the C descriptors.

## CFF width checks and optimizer agreement

**Delivered in [#368](https://github.com/CrispStrobe/ack/pull/368).** The
[implementation contract](EM-FLOAT-CONVERSIONS.md),
`tests/wide-integers/em-float-convert.py` and
[qualification record](audit/2026-12-14/em-cff-qualification.md) cover the
scoped repair. The exact head passed all 126 full push steps, 927 checks on
each native host width, a fresh 816-case installed-SDK replay and all 14
required public Node/browser gates. The observations below describe the
unchanged predecessor and are retained as the motivation for the repair.

The [probe](audit/2026-12-14/probe-em64-cff.py) ran against the component
build of `43dbe8b8` on Linux x86-64. The [72 observations](audit/2026-12-14/em64-cff-preflight.json)
include all three models, plain assembly and both compact optimizers.
The following results agree across models. “Same” means that comparing the
four result bytes to the four original bytes succeeded.

| Input and widths | Plain | Both optimizers | Decoded optimized CFF count |
| --- | --- | --- | ---: |
| 1.0, 4 → 4 | Same | Same | 0 |
| 1.0, negative zero or quiet NaN `0x7fc00001`, 4 → 8 → 4 | Same | Same | 0 |
| Signalling NaN `0x7f800001`, 4 → 8 → 4 | Different | Same | 0 |
| Unsupported 2 → 2 | EILLINS | Same | 0 |
| Unsupported 4 → 16 → 4 | EILLINS | Same | 0 |
| Unsupported 3 → 14 | Same | Same | 1 |

The 3 → 14 pair shares a decimal dispatch key with 4 → 4. In the other
invalid cases the [compact patterns](../util/opt/patterns) erase the
instructions before the interpreter can reject them. A legal-width check
alone cannot justify the widening round trip for arbitrary source bits.
The signalling-NaN observation establishes a byte difference on this host.
It does not establish a portable NaN payload convention.

To repeat the observations with the interpreter, assembler and both
optimizers from a staged build, run

```sh
python3 doc/audit/2026-12-14/probe-em64-cff.py \
  --staging .obj/staging --output .obj/cff-observations.json
```

### Acceptance criteria

1. Read both widths as unsigned model words. Accept 4 and 8 independently.
   Preserve the operand and reject malformed sizes before a floating read,
   even with TEST clear or ECONV masked. Retain function-result invalidation.
2. Restrict identity folding to valid equal widths. Remove the unrestricted
   widening round-trip fold unless byte and trap equivalence is demonstrated
   for its inputs. Keep a decoded optimizer regression for every row above.
3. Verify literal and runtime sizes, both zero signs, subnormal boundaries,
   finite midpoint neighbors, infinities and NaNs. Define the observable
   NaN behavior for actual format changes and check it on every host.
   For 8 → 4 cover finite overflow and underflow without relying on an
   out-of-range host cast. Test subsequent traps, stale function results,
   stack sentinels and store/reload paths.
4. Compare plain and optimized output on both native long widths, replay
   the installed Linux SDK and retain public Node and three-browser results.
   Check EM24 natively and require explicit public refusal.

## CFI and CFU range and exception policy

**Delivered in [#371](https://github.com/CrispStrobe/ack/pull/371), merge
`2efed95d`.** The [implementation contract](EM-FLOAT-INTEGER-CONVERSIONS.md)
defines truncation before signed range checks, finite low-bit recovery,
nonfinite results, independent width validation and returning-handler stack
effects. CFU retains its nontrapping value policy. The
[qualification](audit/2026-12-14/em-float-int-qualification.md) covers all
126 full push steps, 1,320 checks on each actual native host width, a fresh
1,191-case installed-SDK replay and 126 fresh installed C controls. All 15
required public steps from run `49227404325` have result
`success`; original public-artifact audit status is
**pending**. The
[original SDK probe](audit/2026-12-14/em64-float-integer-baseline.json)
retains 1,512 predecessor observations. Keep the observations and acceptance
criteria below as the motivation and regression contract for the repair.

The [instruction table](em/assem.nr) specifies the stack order. The
[historical interpreter](em/em.i) truncates signed input before checking
the word result. Its unsigned path uses a different expression and covers
fewer destinations. The [pre-increment implementation](https://github.com/CrispStrobe/ack/blob/022249aa17c9691fcf70540f465122c5e3ad2e1b/util/int/do_conv.c)
used a signed upper-bound check before truncation and unchecked unsigned
casts. The two sources do not settle the policy for NaN or infinity.

1. Record existing in-range behavior before extending destinations to
   eight bytes. Include `32767.5` and `-32768.5` on two-byte words to
   expose the asymmetry of checking before truncation. Separate signed
   overflow, negative-to-unsigned and fractional-to-zero cases. Document
   how masking, TEST and a returning handler each affect the result.
2. Validate 4/8-byte floating sources and whole-word integer destinations
   independently. Classify the floating representation before conversion.
   Define deterministic outcomes for nonfinite and out-of-range operands.
   Check integer bounds exactly, including the adjacent representable values
   around 2^63 and 2^64. Never evaluate an unrepresentable host integer cast.
3. Retain exact rational and byte expectations for both signs, both zero
   encodings, subnormals, integer endpoints and fractional neighbors.
   Check traps and recovery on all three optimization routes, with fatal
   undefined-behavior and float-cast-overflow sanitizers for the component.
   Repeat the native, installed and public qualification above.
