# 8051 matrix execution and measured memory profiles

The generic target matrix can execute its maintained examples on every i51
target when the examples match the available RAM. Two bounded preflights exposed
an inherited gap: the STC runner previously skipped console profiles, so normal
image generation did not establish that the linked program fitted in RAM.

The measurements below use the actual matrix fixture generation, native compile
path and execution checks. The STC12/STC15 exploratory run removes only the
runner's integer-profile restriction in memory; it does not change the compiler
or runtime. All observations are CPU emulation, not physical-board claims.

## Console cases before profile selection

The mcs51 path passes **24/24 cells**: two fixtures at both optimisation levels
for C, Pascal, Modula-2 and BASIC console output, plus Fortran and Occam integer
profiles. It uses CPU part 2, a 100,000,000-cycle bound, exact output followed by
the zero exit byte, no newline normalization, and empty stderr.

The STC12/STC15 console preflight compiles all **32/32 cells**, but executes only
**22/32 successfully**:

| Target | C | Pascal | Modula-2 | BASIC |
| --- | ---: | ---: | ---: | ---: |
| stc12 | 4/4 | 4/4 | 0/4 | 0/4 |
| stc15 | 4/4 | 4/4 | 4/4 | 2/4: hello only |

The ten failing cells emit the actual startup byte `ED`, with no stderr.
The generic text receipt renders this non-UTF-8 byte as a replacement character;
the separate raw-byte receipt preserves it exactly. Linker measurements explain
the failure before any source-level calculation runs. The values are identical
at `-O0` and `-O1`:

| Target / fixture | Static end | Main-stack top | Difference |
| --- | ---: | ---: | ---: |
| stc12 / Modula-2 hello | 1,206 | 928 | -278 |
| stc12 / Modula-2 integers | 1,214 | 928 | -286 |
| stc12 / BASIC hello | 1,006 | 928 | -78 |
| stc12 / BASIC integers | 3,065 | 928 | -2,137 |
| stc15 / BASIC integers | 3,065 | 1,696 | -1,369 |

These are linked addresses, not measured peak stack use. The startup code also
requires a minimum stack reserve. All listed images already fail even without
that additional reserve. Their failures reproduce in the previously qualified
installation before PR82's float ABI work, so they are not newly introduced by
that change.

The measured matrix choice is therefore console examples for STC12 C/Pascal
and STC15 C/Pascal/Modula-2, with checked integer examples for STC12 Modula-2/BASIC
and STC15 BASIC. Fortran and Occam retain their existing integer examples. This
keeps the language/platform pairs and makes their advertised fixtures executable.

## Integer cases after profile selection

On STC15, BASIC arithmetic, branches and `ON ERROR` pass **12/12 controls**:
three fixtures, each with a correct and deliberately wrong expectation, at both
optimisation levels. These use the same previously qualified installation as
the failing console measurements.

| STC15 BASIC fixture | Decoded image bytes | Static end | Initial space below stack top |
| --- | ---: | ---: | ---: |
| Arithmetic | 4,558 | 194 | 1,502 |
| Branches | 4,355 | 188 | 1,508 |
| ON ERROR | 4,232 | 186 | 1,510 |

The ordinary positives emit only the zero exit byte. The wrong expectations
take real BASIC error paths, producing `LINE 0:ERROR 3` or `LINE 0:ERROR 5`, a
newline, and status `FF`. The `ON ERROR` positive first reports its deliberately
handled error 3 and then exits zero; its wrong expectation reports error 5 and
exits `FF`. The raw receipt distinguishes those streams exactly.

An independent preflight of the PR82 combined installation qualifies the new
STC12 Modula-2/BASIC integer selection: **8/8 canonical positive cells and 8/8
wrong-oracle controls**. Modula-2 arithmetic/array images are 5,760/6,024 bytes;
BASIC arithmetic/branch images are 4,528/4,325 bytes. The positives emit only
zero. The wrong Modula-2 expectations produce errors 123/125 and status
`7C`/`7E`; the wrong BASIC expectations produce the matching error diagnostic
and `FF`. This receipt identifies its independently rebuilt installation with
inventory SHA256 `2f5348332c4b932fe7923e7a93b7b0c1622e69eae73ee7fd8db27ec746b38b74`.

The old-installation and PR82-installation receipts are explicitly separate;
their comparison does not imply identical compiler/runtime bytes. Both retain
source, fixture, runner and installation identities and unchanged-input checks.
The final clean package matrix must repeat execution with the final combined
installation and hosted compiler output.

## Retained evidence

The [audit manifest](audit/2026-12-01/i51-matrix-capacity/manifest.json) identifies
compressed receipts for the mcs51 positives, STC console exploration, raw
capacity failures, STC15 BASIC controls and the independent STC12 positive/wrong
controls. It also retains the latter's exact fixture inputs/driver and a bundle
of before/after linked symbol tables, source text and artifact hashes. Earlier
Occam and small-board receipts remain unchanged.
