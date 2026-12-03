# W64 PR #134: next-increment readiness review

**Read-only readiness/source review, 3 December 2026 (Europe/Berlin).**
This records source inspection and historical CI observations. It is not W64
integration, a fresh build, fresh qualification, or a release claim. No source
files, branch refs, or remote state were changed by the review. This report is
its only written deliverable.

## Compared source identities

- PR: <https://github.com/CrispStrobe/ack/pull/134>
- W64 head: `33fe687592ae73fd49b5d6880a4d001629654900`.
- Main: `fcb1bb595a5f8d8a50963127993ff999cd42dead`.
- Merge base: `78e42220030ea1198576da8fa70bf34940a58aea`.
- Calculated merge tree: `b867d4bb45d3e411066e05daf7fe53d532565e33`.
  This is an unqualified merge-tree calculation containing conflict markers,
  not an integrated commit or a tested checkout.

## Conflict map

Only two textual conflicts occur; compiler, runtime, tests, and workflows merge
without textual conflicts.

| File/location | Resolution |
| --- | --- |
| `PLAN.md`, F4 introduction | Combine main's bounded-progress warning with #134's two audit links and independent-oracle description. Retain the full-image initializer and integer-execution/conversion gaps. Preserve the complete W64-1–W64-4 checklist and approved desktop/native64 scope. |
| `doc/README.md`, Start here table | Keep main's shared-roadmap description, then add #134's Exact integer boundary audit and Wide EM transport and language inventory rows. |

The clean roadmap merge also introduces stale present-tense wording: "Open
#133 supplies the concurrent browser external-EM lane" and its following
sentence. Remove those sentences or explicitly bind them to the original W64
audit checkpoint; #133 is already merged. Retain the preceding W64 audit links.

Update `doc/W64-INTEGER-BOUNDARIES-2026-12-03.md`'s top hosted-CI-pending status,
pending CI table row, and pending Windows process-control statement using the
historical results below. Keep original counts, failures, source identities,
and raw evidence intact. Record any reconciled candidate separately; historical
passes do not qualify changed source.

## Shared frontend and i51 interaction

Main changes `lang/cem/cemcom.ansi/idf.c`: local objects larger than a word get
word alignment when their natural alignment is smaller, supporting initialized
array block copies. #134 changes `ch3bin.c`, `cstoper.c`, and `cstoper.h`: check
constant shift counts before narrowing, reject evaluated invalid constant
division/remainder, and preserve unevaluated operands without invalid host
arithmetic. Preserve both changes. Their shared frontend affects all C targets,
and combined-source output/layout must not inherit old artifact hashes.

Main's `mach/i51/be/fold.h` now folds negative signed division/remainder with
truncation toward zero, refuses zero and signed-minimum/-1, narrows eligible
long expressions, and simplifies labels/branches. These semantics pass through
#134's frontend checks first. Main's i51 backend/runtime work is distinct from
#134's i386/m68020 `divrem8.s` helpers and code-generator tables; no implementation
replay or i51 port is required.

Focused existing controls are:

- `mach/i51/tests/fold.c`: signed division/remainder, conversions, shifts;
  preserve its requested `-O3`.
- `mach/i51/tests/narrow.c`: narrowing and constant-versus-runtime long shifts
  from 8 through 31.
- `tests/plat/core/localinit,e,.c`: odd-sized initialized arrays and neighboring
  locals.

Do not substitute `constant-errors.py --platform stc12`: that harness requires
32-bit int and 64-bit long long. `i51-suite.py` has no `--only`; it supports sets
and skips, and automatically includes extra i51 fixtures. Account for the actual
selected set when reporting a focused run.

The calculated workflow merge preserves main's EM22/CP-M/pc86 ingress,
instruction-budget, and independent asm51 checks while adding #134's numerical
and native-host controls.

## Historical observed CI

These observations were retained from the **3 December 2026 intake**; this
review did not rerun or independently refresh them. Dates here identify the
observation checkpoint, not inferred runner start times.

| Source / gate | Recorded observation |
| --- | --- |
| Final head `33fe6875`, Linux | Passed: <https://github.com/CrispStrobe/ack/actions/runs/47083144177> |
| Final head, numerical | Passed: <https://github.com/CrispStrobe/ack/actions/runs/47083144098> |
| Final head, consumers | Passed: <https://github.com/CrispStrobe/ack/actions/runs/47083144113> |
| Production source `509b33c5bd66026336174cc39535e53ee80e3ac7`, full Wasm | Passed: <https://github.com/CrispStrobe/ack/actions/runs/47081552274> |
| Final-head native-host workflow | <https://github.com/CrispStrobe/ack/actions/runs/47083266619>: Windows job `144172494213` passed; macOS cancelled before steps/runner assignment. No macOS compiler failure was observed. |

## Bounded continuation

1. Recheck current main and merge it into the existing #134 branch without
   rewriting history. Recalculate conflicts if main has advanced.
2. Resolve the two documentation conflicts and stale status wording above.
3. Build the actual combined source; run the supplied **84 runtime cells** and
   **147 constant checks per target** for linux386/linux68k. Include the existing
   i51 controls addressing the shared-frontend interaction.
4. Save the candidate remotely and collect its applicable source-bound CI once.
   Close the missing native macOS build and **145 frontend checks** on that
   candidate, recording actual host architecture.
5. Update delivery status with actual source identities and observed results.

`ccpp.yml` uses `macos-latest`; native-host jobs run on manual dispatch or the
existing `ci:full`/`ci:compiler` PR-label conditions. There is no Mac-only dispatch
input; manual dispatch also schedules Linux and Windows. Do not promise a
Mac-only dispatch without an intentional workflow change.

The new 84-cell wide-integer matrix remains native-hosted. Existing full-Wasm
success does not establish Wasm-hosted execution of these new fixtures. General
full-EM integer64 arithmetic, wide addresses, and native64 targets remain open.
