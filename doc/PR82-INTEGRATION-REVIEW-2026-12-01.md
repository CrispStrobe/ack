# i51 binary32 integration review — 1 December 2026

## Decision and source boundary

The floating-point work from [PR #82](https://github.com/CrispStrobe/ack/pull/82),
head `37383357b84871d270f4829ded0bb844ac690ed4`, can be incorporated with the
resolved integration changes and the comparison repair described below.
The reviewed integration base was `2ec4355f340f9d0eb924a9a12166c257dc9e7303`.
The private resolved source tree before the later evidence-retention addition
was `41f4e69414f5ef73b0f48df6250e5e545855b2a0`. The upstream PR was subsequently
merged externally; preserving that ancestry does not replace these checks.

This review rebuilt the complete mcs51 and stc12 compiler installations and
language archives in an isolated checkout. The descriptor change makes
`float`, `double`, and `long double` four bytes. Libraries built for the previous
double width must therefore be rebuilt together. The public native/Wasm package
and all five i51 destinations still require the final combined-package gates.
These component receipts do not make a general floating-point conformance claim.

The canonical integer fixtures are unchanged. Where the small device cannot
hold a console program, the editor must select an independently passing integer
profile instead of presenting that console program as executable.

## Resolved overlap

The ordinary three-way merge had eight conflicted paths:

| Paths | Required resolution |
| --- | --- |
| `mach/i51/be/be.c` | Keep the integration's portable output buffer and branch relaxation; route new `fltop` and `fcon` output through `emitf`; emit real floating constants. |
| Five i51 `plat/*/descr` files | Preserve Fortran linkage and the compact Occam profile; change double/long-double width to four; place the optional `libfp.a` before ordinary libc. |
| `scripts/i51-suite.py` | Keep bounded execution, artifact receipts, and actual status checks; add the floating test set and per-fixture `-fp` request. |
| `.github/workflows/ccpp.yml` | Keep existing gates and artifact upload; add floating checks and the specifically measured capacity cases without restoring obsolete exclusions. |

The new PR helpers originally used `printf`. Merely resolving the visible
conflict around the constant-emission call would leave those direct calls in
place and bypass the integration's procedure buffer. The resolved implementation
uses `emitf` in both helpers. `mach/i51/be/ra.h` is unchanged by the PR, so the
ordinary-call full-stack flush and coroutine frame/pool exclusions remain intact.

The new `tests/wasm/i51-float-output.c` exercises actual binary32 constants and
multiply/add helpers in a buffered procedure. `scripts/test-i51-output.py` now
checks the exact encodings of 0.1 and 1.5 and requires both floating calls to
appear between the procedure's label and the next procedure. It also compares
native and Wasm assembly byte for byte. The complete gate now has 75 cells;
its six new native placement/constant checks passed in this review, while the
Wasm side is reserved for the final package gate.

## Repaired subnormal comparison defect

The PR documents subnormal operands as zero. Arithmetic implemented that policy,
but `.cmf4` compared the original packed bits. An independent four-value test used
the smallest and largest positive and negative subnormals:

```
00000001  007fffff  80000001  807fffff
```

All four added to zero as specified, yet their comparison masks were `38` or
`0b`, indicating nonzero values. Under the declared policy each mask must be
`26`: equal, less-than-or-equal, and greater-than-or-equal. The original random
generator never selected exponent-zero subnormal operands, so it missed this
case.

The repair flushes each packed subnormal to signed zero before comparison. It
preserves the other operand's saved NaN result and leaves normal, infinity, and
NaN encodings unchanged. `mach/i51/tests/float-subnormal.c` supplies the four
independent boundary cases and a deliberately wrong mask control. The random
generator now produces subnormal operands too.

The [before receipt](audit/2026-12-01/pr82-integration/subnormal-before.json.gz)
records all four mcs51/stc12 and `-O0`/`-O1` combinations failing the correct
fixture with status 91. After repair, all four pass; changing the expected
comparison mask deliberately still fails with status 91. The runtime clobber
table check passes without changing the existing clobber contract.

## Measured native results

The [combined receipt](audit/2026-12-01/pr82-integration/combined-native.json.gz)
passes 56 exact CPU observations: 40 successful programs, eight deliberately
wrong-oracle failures, and eight explicitly named capacity rejections. Source
and compiler-installation identity checks remain unchanged throughout the run.

- Both optimization levels on mcs51 and stc12 produce the exact expected bytes
  for C floating constants, four-byte double and long double, arithmetic return
  values, and rounded integer conversion. The values include 1.0, 0.1, negative
  zero, the largest finite binary32 value, 2.5, 3.25, 3.75, and 16777217 rounded
  to 16777216.
- C, Pascal, Modula-2, BASIC, and Fortran real arithmetic/call probes pass on
  mcs51. The Pascal probe uses an explicit newline. This checks arithmetic and
  calling conventions; it does not claim every language's formatted real I/O.
- The raw EM retained-argument fixture and its wrong-result control pass on
  both targets at both optimization levels. The mcs51 Occam channel program
  still produces exactly `100000\r\nABCD\r\n` followed by status zero. The
  existing stc12 channel heap-capacity rejection remains explicit.
- The maintained `float.c` and `floatbench.c` pass on both targets. The `-fp`
  formatted-I/O test passes on mcs51; stc12 rejects it with the measured reset
  capacity status `ed`.
- Four random differential runs each use 512 operand pairs, seed 7, and both
  optimization levels on the two CPU models. They pass the exact Fraction
  oracle with its stated NaN and boundary policies, including the newly
  generated subnormal operands. This is bounded evidence, not exhaustive IEEE
  conformance.

## Console RAM limits and integer profiles

The current canonical mcs51 matrix passes all 24 native cells under the new ABI.
On stc12, the C/Pascal console and Fortran/Occam integer cells pass; eight
Modula-2/BASIC console cells stop with `ed`. The old-ABI comparison demonstrates
that the same eight stc12 failures were already present.

| Canonical stc12 hello | Old ABI static end | New ABI static end | Main stack top |
| --- | ---: | ---: | ---: |
| BASIC | 1006 | 994 | 928 |
| Modula-2 | 1206 | 1313 | 928 |

These images exceed the available static-memory boundary before reserving any
main stack. Full `ack -v2` linker traces confirm that neither image includes the
optional `libfp.a`; the limit cannot be fixed by omitting `-fp`. The
[link/capacity receipt](audit/2026-12-01/pr82-integration/console-capacity.json.gz)
contains the exact linker arguments and symbol measurements.

An independent agent then ran the canonical stc12 Modula-2/BASIC integer
profiles against this exact rebuilt installation. All eight positive cells
and all eight deliberate wrong-oracle controls passed with exact diagnostics
and status bytes. See the
[integer-profile receipt](audit/2026-12-01/pr82-integration/stc12-integer-profile.json.gz).
The old ABI also has a separately measured stc15 BASIC-integer console failure
(static end 3065 versus stack top 1696). Final profile selection and all-target
package execution are integration work outside this two-target component gate.

## Maintained floating gate and retained evidence

`scripts/i51-float-diff.py` now accepts optional `--output`. It preserves the
generated C program, HEX image, raw UART and diagnostic bytes, compiler commands,
exit statuses, source/runner/staging hashes, comparison results, and final
unchanged checks in `qualification.json`. It requires the complete output length,
final marker, zero guest status byte, successful emulator status, and no emulator
diagnostic. An execution budget of one cycle is a real failing control: the gate
returns failure and retains a failed receipt. The previous invocation without
`--output` still passes.

Run the final immutable installation at both optimization levels, for example:

```sh
python3 scripts/i51-float-diff.py \
  --staging .obj/staging --emu8051-run .obj/emu8051-run \
  --plat stc12 --part 0 --count 512 --seed 7 --optimize 0 \
  --output .obj/i51-float-stc12-O0
```

Repeat with `--optimize 1` and with `--plat mcs51 --part 2`, using fresh output
directories. The [manifest](audit/2026-12-01/pr82-integration/manifest.json)
records compressed receipt and retained-probe hashes. The native/Wasm
assembly-byte gate and full package matrix remain required before advertising
the rebuilt package.
