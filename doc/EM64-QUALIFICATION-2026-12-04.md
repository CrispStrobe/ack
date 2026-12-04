# Reconciled EM64 qualification — 4 December 2026

## Scope and reconciliation

This continuation completes the pending qualification work in
[#151](https://github.com/CrispStrobe/ack/pull/151) before extending the full
interpreter's operation set. The initial combined checkpoint is
`1c33bb44a9a9a7390485efab8688050c98e8607f`, tree
`3746b1f102a0f8422267b1861bcf0249dc04fcbc`.

The intake read `PLAN.md` and the shared roadmap, inspected all 157 remote
branches and 25 recent PRs, and checked all six open PRs. Current main
`5c3397562c445045bc0b906ef22dd87c2696dc59` preserves newly merged #152's
8086 division repair and #153's i51 optimizer/runtime changes. The continuation
preserves complete candidate histories from #134, #136, #149, #150 and #151.
The latest #150 evidence commit is included, not only its production patch.
The [saved intake](audit/2026-12-04/em64-continuation/intake.json),
[branch inventory](audit/2026-12-04/em64-continuation/remote-branches.json) and
[ancestry proof](audit/2026-12-04/em64-continuation/composition.json) bind those
observations. The MINIX68K pilot #127 remains separate.

The existing i51 volatile/setjmp repair still applies: #153 changes other
parts of `ra.h` but leaves the defective synthetic argument-candidate scan
untouched. The repair merged without conflict. Its earlier before/after
receipts qualify the earlier source; fresh combined regression gates must
cover the new optimizer/runtime composition.

## Browser qualification defect

The #149 full-Wasm run
[47199799766](https://github.com/CrispStrobe/ack/actions/runs/47199799766) and
#151 run
[47208850123](https://github.com/CrispStrobe/ack/actions/runs/47208850123)
both stopped at the exact64 public-runner step. The arithmetic browser step
and later broad matrix steps in the latter run were skipped. Native-host
success does not turn these failed workflows into passes.

The fatal paths correctly report the expected exit status and diagnostic.
`util/int/io.c` invokes `core_dump()` while the interpreter is running;
`util/int/core.c` writes `int.core`. The public runner returns working-directory
files and exposes `int.mess` separately. The test incorrectly required an
empty returned-file map for fatal interpreter refusals, so it rejected the
legitimate diagnostic as leaked state.

The repair changes the test contract only. Known fatal fixtures explicitly
expect a core dump. Validation checks the ordered core headers, model and
image identity, bounded register/layout fields and complete dump length.
Normal successful programs still require exactly their declared file set.
Missing, malformed or unexpected diagnostics remain failures, as do wrong
status, stdout, stderr, model and package identities. Live negative controls
and fresh-run checks exercise these requirements. No production runner file
is filtered, and no provenance check is disabled.

The focused ELF32/ELF64 workflow now watches the shared public-runner test
inputs as well as native fixtures, so changes to their common contract request
fresh actual-host validation.

## Qualification and delivery status

Fresh complete-source gates are required before integration. The retained
package replay diagnoses and checks the harness repair against unchanged
compiler/runtime bytes; it is not a new package build and does not qualify
the newer i51 composition. Final source, run and artifact identities are
recorded in the following qualification checkpoint when observed.

An independent source review found no new defect in the unsigned64 operations,
fixed-width stack helpers, exact initializer parser or sign-bit comparison
mapping. This is review evidence, not an execution result. The intended native
223-check arithmetic suite and 141 public-runner fixtures must be tied to
their actual reports and source identities.

Local source `1c33bb44` passes all 343 initializer-parser cases on an actual
ELF64 host. Its ELF32 build preflight stops on missing multilib headers, and
the full native build preflight stops on the missing C `libconfig` dependency.
Those local preflight failures execute no interpreter/arithmetic cases and
are not semantic failures or passes. The hosted gates retain the complete
build and cross-ABI responsibilities.

## Behavior and remaining boundaries

The combined source contains exact I8/U8 constants and CMI8/CMU8 comparison,
plus ADU8, SBU8, MLU8, DVU8 and RMU8 in the full interpreter. Unsigned addition,
subtraction and multiplication wrap modulo 2^64. Division and remainder retain
fatal and ignored-zero-divisor behavior, including restoration of the trap
mask. Expected arithmetic results come from independent Python integers and
raw byte/CMS8 checks, not the new typed initializer/comparison implementation.

EM22/EM24/EM44 word, pointer and image layouts are unchanged. Public EM24
execution remains an explicit refusal; native EM24 is qualified separately.
Signed arithmetic, shifts, conversions, installed SIG/RTT divide-trap handlers,
wide-address models, native64 backends, consumer pin changes and a durable
release remain outside this increment. Full W64-1, SC01 and the integrated
desktop milestone remain open.

Earlier source-specific evidence remains in the
[W64 boundary report](W64-INTEGER-BOUNDARIES-2026-12-03.md),
[exact64 value report](EM64-VALUES-2026-12-03.md),
[unsigned arithmetic report](EM64-UNSIGNED-2026-12-03.md) and
[i51 repair report](I51-VOLATILE-SETJMP-2026-12-03.md).
