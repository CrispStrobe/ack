# MCG scalar-local and optional-storage repairs

This document records the source-bound `1108af32b` checkpoint. The later
[HOL and required-initialization repair](MCG-HOL-2026-11-30.md) extends its
explicit required-nonzero exclusion and preserves these original receipts.

Two MIPS code-generation defects exposed by the Algol 68 runtime are repaired:
whole-object SSA promotion (`ccbf255e0`) and optional BSS fill patterns
(`1108af32b`). The original `onend.e` and `run68g.e` modules now compile at both
`-O0` and `-O1`. The independent execution controls and existing MIPS language
regressions pass. Complete Algol 68 runtime execution and hosted-package
qualification remain separate gates; compiling these modules alone does not
advertise the Linux MIPS Algol 68 route.

## Whole-object local promotion

The EM register message identifies an object, its size and its priority as a
register candidate. MCG's old SSA pass treated every hinted object as a scalar
and matched its loads/stores only by starting frame offset. In `onend.e`, a
16-byte set was initialized by separate four-byte stores. The pass treated the
first store as a definition of the entire object and created a 16-byte phi with
four-byte inputs. A later eight-byte load failed type inference because MCG has
no scalar value class for the resulting object. Assigning an arbitrary type to
that phi would have hidden the underlying loss of memory semantics.

SSA promotion now requires a one-word or two-word object whose accesses use the
whole object directly. Partial loads/stores, overlapping wider accesses and
escaping local addresses keep the object in memory. Ordinary full-width scalar
candidates still use SSA. The existing type-inference checks remain intact.

The regression constructs EM procedures with and without the same register hint
and compares both with an independent Python bytearray model. Eight fixtures
cover full words/pairs, byte and halfword writes, split pairs and 12/16/32-byte
objects. Every fixture crosses branch joins and loops, uses six input bit
patterns and both branches, and checks adjacent memory guards. At both optimizer
settings, a changed expected byte must produce failure. All **32 cells pass**.
The retained old backend produces wrong output in ten of the sixteen positive
cells; its passing cells are retained too. The original `onend.e` separately
preserves the type-inference abort and the pre-inference IR trace.

## Optional BSS patterns

`run68g.e` declares `bss 2284,-2147483648,0`. The last argument explicitly makes
the diagnostic initialization pattern optional. The EM specification states
this contract in `doc/em/assem.nr`; the read-EM interface exposes it as
`EM_bssinit`. MCG previously ignored that flag and rejected the nonzero pattern.

The parser now reserves the full object as ordinary BSS when initialization is
optional, before dispatching on the suggested pattern's type. The controls
include word, byte, double and pointer patterns, the actual 2,284-byte request,
and required zero initialization. They write all optional bytes before reading
them, so they do not depend on an unspecified initial value, and check every
region after all writes to catch overlap or truncated allocation.

Four execution cells pass, including deliberately incorrect expected bytes at
both optimizer settings. Two additional controls confirm that **required nonzero
word initialization remains an explicit compile rejection**. This scoped repair
does not silently discard mandatory initialization or claim general support for
all required initializer forms.

## Qualification

All final focused receipts are bound to clean `1108af32b`.

| Gate | Result |
|---|---|
| Scalar/local memory controls | 32/32 cells pass |
| Optional BSS and mandatory-pattern controls | 4 execution + 2 rejection controls pass |
| Original A68 modules | Both compile at O0/O1; original four failures preserved |
| MCG numeric conversions and float operations | 4/4 cells pass |
| MIPS frexp/ldexp and instruction encodings | 4 execution + 2 encoding controls pass |
| Linux MIPS Fortran runtime | 18/18 cells pass |
| Linux MIPS Occam runtime and diagnostics | 42/42 controls pass |

The backend was rebuilt from this worktree using the normal `plat/linuxmips/+mcg`
target. Other compiler stages and libraries were copied from the retained
combined native staging reported at `65415d8b3`; only the MIPS backend was
replaced. The baseline MCG source is unchanged between that integration and this
worktree's base `4aebc7e3b`. This is explicit stage reuse, not a claim that the
whole distribution was rebuilt from the repaired source.

The [audit index](audit/2026-11-30/mcg-memory/index.json) contains compressed
before/after receipts, the original failing EM modules, and the SSA trace.
[Build and gate provenance](audit/2026-11-30/mcg-memory/build-and-gates.json)
records the exact build command and boundaries; the local-control receipt
includes every staged file hash. Commands, output bytes, generated fixture
hashes and executable hashes remain in the reports. Native Linux CI runs both
new gates and retains their artifacts alongside the other runtime receipts.
