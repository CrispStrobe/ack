# Pascal signed division under checked EM

The shared Pascal `_dvi` and `_dvil` helpers now execute negative operands and
minimum signed integers with EM conversion checks enabled. The source change is
`6739cc6d8`; language controls and the native CI gate are `a5f1817d6`. This is a
runtime correctness repair needed by the interpreter-hosted Algol 68 bootstrap.
It does not declare another maintained target or qualify the final Wasm package.

## Defect and semantics

The helpers accept unsigned arguments containing the caller's signed operand bit
patterns. The previous implementation cast each operand to a signed type to test
its sign, then negated that signed value. Checked EM correctly rejected a
negative operand's out-of-range unsigned-to-signed conversion. Host UBSan also
rejected negation of the minimum signed integer. The actual bootstrap reached
this defect when Pascal's tailor program evaluated a division with operand
`-404`.

The repair detects signs by comparing against `INT_MAX` or `LONG_MAX`, computes
magnitudes with unsigned subtraction, and divides those magnitudes. Only a
quotient already shown to fit the signed positive range is cast back. The
minimum negative result is returned directly from `INT_MIN` or `LONG_MIN`.
Consequently valid signed division still truncates toward zero. Existing Pascal
MOD still returns a nonnegative remainder for a positive divisor; its code was
unchanged and is covered by the same boundary vectors.

Zero division explicitly raises `EIDIVZ` (6) before the division and returns zero
if the trap handler resumes. The unrepresentable `MIN / -1` explicitly raises
`EIOVFL` (3) and returns MIN if resumed, matching checked EM DVI's fallback.
`MIN / 1` remains a valid result. No conversion trap is masked by the repair.

## Independent execution controls

[`scripts/test-pascal-division.py`](../scripts/test-pascal-division.py) generates
320 signed operand pairs for each supported width: a Cartesian product of
minimum/maximum values, neighbors, both signs, zero, and ordinary divisors,
followed by deterministic random pairs. Python arbitrary-precision arithmetic
supplies the quotient and positive-divisor remainder oracle. Each positive
helper cell checks both `_dvi` and `_dvil`, including trap number, trap count and
resumed result. A false expected quotient must fail its otherwise identical
control.

The helper fixture is C so it can observe `_trp` without terminating the process.
For EM, a separate EM routine enables every trap during those calls, and the
executable's `FB_TEST` bit is checked. Thus normal C startup cannot hide invalid
signed conversions. The ordinary C mask is restored only before libc output.
A separate Pascal program exercises actual frontend-generated DIV/MOD calls,
including 16-bit integers and 32-bit longs on EM22. It constructs large long
values arithmetically because Pascal does not support long literals. A changed
assertion must produce its exact failure status and diagnostic.

| Route | Cells | Result |
|---|---:|---|
| Host ASan/UBSan, 32-bit int and 64-bit long | 4 | Pass |
| Linux i386 CPU emulation | 8 | Pass |
| Linux m68k CPU emulation | 8 | Pass |
| Linux MIPS CPU emulation | 8 | Pass |
| Linux PowerPC CPU emulation | 8 | Pass |
| Full checked EM interpreter, EM22 | 8 | Pass |
| Full checked EM interpreter, private EM44 bootstrap staging | 8 | Pass |

Each target's eight cells cover the helper fixture and Pascal fixture at `-O0`
and `-O1`, with positive and deliberately incorrect expectations. The two
receipts repeat the four host cells; there are **4 distinct host and 48 target
cells**. The full checked interpreter records its ordinary line-information and
monitor warnings in the receipts, including the deliberate Pascal assertion
trap; they are not suppressed.

The exact same runner against the pre-repair `mdi.c` preserves failures:
UBSan reports signed minimum negation, direct EM44 calls trap with a conversion
error, and actual Pascal exits with conversion error at the first negative DIV.
Those failures are not counted as successful negative controls. The initial
Linux receipt also preserves a harness expectation correction: MIPS reports its
executable pathname in Pascal diagnostics, whereas the other routes report the
source filename. Final checks require the exact pathname and assertion line.

## Source and stage boundaries

The final receipts are bound to clean `a5f1817d6`. The Linux/EM22 staging was
copied, with symbolic links dereferenced, from the combined native staging
reported at `65415d8b3`. The EM44 supplement uses the private aligned bootstrap
staging. Both runs compile the repaired `mdi.c` explicitly beside the controls;
they do not claim that every staged runtime archive was rebuilt. Full stage
hashes, runner hashes, source hashes, commands, executable hashes and observable
output are retained in the
[audit index](audit/2026-11-30/pascal-division/index.json) and
[stage provenance](audit/2026-11-30/pascal-division/stage-provenance.json).

The Linux native CI builds the optional full EM interpreter, executes this gate
on maintained EM22 and all four Linux targets, and uploads its receipt and
artifacts even on failure. The private EM44 bootstrap remains a separate
supplement. Final combined small-board and hosted-package gates must consume the
repaired archive before claiming their new sizes or package identity.
