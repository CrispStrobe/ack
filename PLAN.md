# ACK development plan

Status: active; foundation audit completed on 2026-11-29. A1–A3 and B1–B2
are complete in the audit integration. The foundation audit's compiler, runtime,
and package qualification is bound to `f0a71544`; its closing changes only record
evidence and plan status. Later qualification is recorded separately below.
This file is the maintained roadmap for the CrispStrobe fork.
Completed work needs linked evidence; an unchecked step is a proposal, not a
support claim.

The [numerical and host-filesystem follow-up](doc/REPAIRS-2026-11-29.md)
completes A4's decimal-conversion substep and A5's host-filesystem repairs,
reviews concurrent PRs #15/#16, and qualifies the extracted Linux package route.
All six workflows passed at `8ef2b7bd`; closing changes only record documentation
and evidence. The [follow-up validation record](doc/audit/2026-11-29/followup-validation.json)
and [full relocation receipt](doc/audit/2026-11-29/followup-relocation.json) bind
those results to exact source and package identities. Other A4 steps and B3
remain open.

The [IEEE constants and signed-zero follow-up](doc/IEEE-CONSTANTS-2026-11-30.md)
completes A4's scoped binary32/binary64 constant and signed-zero repair,
including EM emission and C runtime comparisons on linux386/linux68k. All six
workflows passed at `ed1c6d4c`. The
[qualification report](doc/IEEE-CONSTANTS-2026-11-30.md#qualification) and
[validation record](doc/audit/2026-11-30/validation.json) bind those results to
the exact compiler revision and source tree. A4 remains open for integer/scanner
work. This phase does not close package distribution, fresh DOS/CP/M guest
execution, interpreter, browser, or hardware qualification.

The [audit ledger](doc/AUDIT-2026-11-29.md) records verified defects, regression
commands, qualification results, and remaining limitations. Its
[branch inventory](doc/audit/2026-11-29/branch-inventory.json) preserves the
starting heads. The [validation record](doc/audit/2026-11-29/validation.json)
binds passing runs and verified package hashes to exact source identities.
New integer-library work in PR #13 appeared during the audit
and is included in the reviewed integration; it was not an overlooked PR in
the initial inventory.

## Purpose and boundaries

**ACK is a multi-language compiler toolchain bringing established programming
languages to retrocomputers, modern hosts, and future embedded targets.**

Develop the shared Amsterdam Compiler Kit infrastructure so improvements can
serve C, Pascal, Modula-2, and ACK BASIC. Preserve the historical manuals and
attribution. Keep ACK useful independently of Brickwright, with the native
`ack` driver as the supported command-line interface. Integration helpers should
describe and qualify that driver, rather than become a competing compiler driver.

The near-term order is **correctness and honest qualification; approachable
documentation and controlled artifacts; wider language coverage; then browser
hosting and additional hardware**. Documentation and packaging can proceed in
parallel with repairs, but passing a build is not a release-quality claim.

Three separate WebAssembly questions must remain separate:

1. Hosting existing ACK compiler stages in WebAssembly to emit existing target
   executables (first browser milestone).
2. Running EM programs in a maintained interpreter or translated runtime.
3. Generating WebAssembly application output from ACK.

Likewise, an architecture backend, a platform runtime, a board support package,
and a tested application route are different deliverables.

## Baseline and evidence policy

The starting fork head is [`e1fe53f9`](https://github.com/CrispStrobe/ack/commit/e1fe53f9305e1bdd5b7a6c5c3191d2b2ce469712),
32 commits (including merges) beyond upstream
[`f735f094`](https://github.com/davidgiven/ack/commit/f735f09412f2a6902dfd815b1be36ba8c3ac294e).
All 12 fork PRs present at the starting inventory were already merged. The
fork-specific `ci/scoped-qualification-20261129` and
`codex/ack-language-plan-20261129` tips are included in that history. The other
62 historical branch heads exactly match upstream; they are preserved history,
not pending fork implementations to combine indiscriminately.

At that baseline, Linux build, DOS/CP/M compilation, and i386/m68k runtime CI
passed. The inherited Windows autorelease built its installer but failed to
force-update `dev`. No published fork release existed at audit start.

Every qualification statement must identify:

- Compiler revision and source-tree identity, including dirty state.
- Language/dialect, target platform/ABI, optimization flags, and fixture hashes.
- Stage: source accepted, object produced, linked, executed, output checked.
- Runtime/emulator version and configuration, bounded run, exit status, expected
  output, actual output, and artifact hashes where execution is claimed.
- Known limitations, failing controls, and untested cells separately from passes.

The earlier eight integer-console DOS/CP/M smoke passes apply to compiler
`3c843306` and repaired bw-board `f9164caa`, not automatically to a later compiler
or every program in those languages. CP/M floating point remains unsupported in
that route. Integer overflow observations are not conformance passes. The DOS
floating-loop probes require an execution environment that implements the
generated x87 operations before compiler behavior can be qualified.

The C corpus figures supplied for planning (2,757 sources, 2,683 unique contents,
14 configurations, 11,644 / 13,370 successful object compilations) are historical
research measurements, not fresh execution results. Any public documentation
must link a reproducible report before treating those counts as current.

## How to execute this plan

Each step below should fit a reviewable PR or a short series of dependent PRs.
Before implementation, name the affected language/platform cells and a
regression oracle. Save working checkpoints to a remote branch; integrate only
after relevant gates pass. Do not rewrite shared history or move released tags.
Update this plan and the capability evidence when a step finishes.

**Common definition of done (DoD):** scoped implementation; regression that
fails before and passes after when fixing behavior; applicable build/runtime
checks; documentation of observable behavior and limitations; evidence bound to
the reviewed revision; clean integration onto `main`; remote head verified.
Passing a regression does not establish language-wide conformance. Preserve
failure receipts needed to reproduce a defect.

Work can proceed in parallel within lanes, subject to the dependencies below.
Do not begin a hardware or browser product claim before its qualification gate.

## Lane A — audit, repairs, and repository consolidation (P0)

### A1. Establish the inventory and preserve all work

- [x] Identify upstream baseline, fork delta, all PRs, and branch ancestry.
- [x] Establish `main` from the existing fork history without rewriting it.
- [x] Land this audit, corrections, and plan on remote `main`; keep the historical
  `default` branch compatible during the transition.

**DoD:** audit records immutable starting heads, fork-specific branches accounted
for, no unmerged current PR overlooked, no historical branch accidentally
reintroduced, remote integration commit verified.

### A2. Audit the recent compiler and runtime changes

- [x] Review floating constant folding and decimal conversion; distinguish IEEE
  runtime values from the compiler's internal constant representation.
- [x] Exercise unsigned 64-bit conversions on i386/m68k across exponent/word
  boundaries and 4-byte/8-byte floating results, with bounded execution.
- [x] Check `printf` length modifiers, argument consumption, signed extrema,
  precision/width, and `%n`; describe `powl`'s actual precision.
- [x] Verify UTF-8/wide-token handling and BASIC integer FOR control, including
  direction, zero step, captured operands, nesting, and overflow limits.
- [x] Review receipts, helper error paths, header dependencies, and CI coverage.

**DoD:** concrete defects have minimized regressions and scoped fixes; findings
and residual gaps appear in the audit report; native and target tests are
reported separately; applicable remote jobs pass at the integrated revision.

### A3. Make regression gates trustworthy

- [x] Bound compiler and emulator execution; retain logs/artifacts on failure.
- [x] Cover the audited numeric/frontend changes automatically and retain
  explicit full-platform qualification as an opt-in expansion.
- [x] Ensure `main` pushes and relevant PR paths actually trigger these gates.

**DoD:** a broken oracle demonstrably fails its job; no unsupported control is
counted as a pass; a green aggregate cannot hide an omitted required check.

### A4. Close numerical compatibility gaps (P0; decimal and IEEE substeps complete)

- [x] Repair the decimal halfway case preserved in
  `tests/cuf64/decimal-rounding.c`, then move it into the required passing suite.
  Use an exact reference across long significands, halfway neighbors,
  subnormals, exponent extremes, and 32-/64-bit hosts.
- [x] Implement explicit quiet NaNs and signed infinities for IEEE binary32/
  binary64 static `NAN`/`INFINITY` initializers. Preserve signed zero through
  constant folding, underflow, conversions, and emission; handle target
  overflow and source-type rounding before widening, comparisons, and
  subsequent arithmetic.
- [x] Preserve special values through compact/readable EM and the generic
  assembler/MCG path, keeping labels distinct from numeric tokens. Apply
  nearest-even IEEE byte emission and diagnose nonfinite integer casts and
  unsupported special-value formats or widths.
- [x] Add opt-in C runtime unordered-comparison helpers for linux386/linux68k,
  with volatile binary32/binary64 predicates, conditions, short-circuiting,
  and counted operand evaluation in the regression suite. Preserve the
  historical EM `cmf` ABI for other languages and targets.
- [x] Complete the scoped IEEE qualification gate: bind all
  required passing host and target results to the reviewed source identity,
  and record limitations. See the
  [qualification report](doc/IEEE-CONSTANTS-2026-11-30.md#qualification) and
  [validation record](doc/audit/2026-11-30/validation.json).
- [ ] Extend integer-library edge cases after the new parsing/scanning repairs;
  separately decide how to replace the inherited 512-character numeric scanner
  limit. Do not infer complete C99 support from `inttypes.h` availability.

**DoD:** original minimized failures pass on the supported targets at both
optimization settings; exact-reference and malformed-input tests pass; behavior
on unsupported formats is explicit; no finite sentinel is advertised as an
IEEE NaN; compatibility documentation states the actual supported subset.

**Decimal evidence:** [exact oracle on four host configurations and 46 target
checks at both optimization settings](doc/REPAIRS-2026-11-29.md#qualified-candidate-and-results).

**IEEE implementation and scope:** [design, regressions, and preserved failures](doc/IEEE-CONSTANTS-2026-11-30.md).
The runtime gate covers C on linux386/linux68k at default optimization and
`-O6`; native arithmetic, byte-emission, transport, and assembler checks have
their own recorded scope. Modula-2 changes are safety guards, not full IEEE
runtime qualification. Non-IEEE formats, signaling NaNs, payload preservation,
floating-environment controls, directed rounding, and extra long-double
precision are not added by this substep.

**IEEE evidence:** all six workflows passed at `ed1c6d4c`, with exact source,
host, target, optimization, and fixture identities in the
[qualification report](doc/IEEE-CONSTANTS-2026-11-30.md#qualification) and
[validation record](doc/audit/2026-11-30/validation.json).
The decimal and scoped IEEE substeps are complete. The integer/scanner step
remains open, including the inherited 512-character numeric scanner limit.
Runtime libc decimal parsing is a separate scope.

### A5. Handle host filesystem failures predictably (P1)

- [x] Make the inherited `sys_maketempfile()` stop promptly on non-`EEXIST`
  errors and audit its callers.
- [x] Make the assembler's `tmpfile()`/temporary-directory requirements explicit
  and coordinate the repair with B3's installation qualification.

**DoD:** missing/unwritable/full temporary directories produce bounded,
actionable failures; ordinary builds and sandbox policy remain intact;
extracted-package compile/link checks pass in a clean supported host.

**Evidence:** [host failures, subprocess arguments, and Linux package relocation](doc/REPAIRS-2026-11-29.md#qualified-candidate-and-results).
Linux/macOS/Windows actual-driver gates passed; the Linux archive passed 32
relocated links and 16 output-checked executions with original staging hidden.

## Lane B — documentation and usable releases (P0/P1)

### B1. Introduce the project entry points

- [x] Add `README.md` and `doc/README.md` with architecture, build prerequisites,
  native CLI examples, language profiles, current evidence, and limitations.
- [x] Preserve `README`, `Copyright`, and historical manuals; link rather than
  rewrite them as modern conformance claims.
- [x] Explain fork changes, independent use, and Brickwright integration.

**DoD:** a new user can choose a documented target, build a compiler, compile one
example, and understand whether it has been executed; links and commands checked
against the current tree; unsupported C99/Unicode/long-double claims removed.

### B2. Replace the inherited mutable nightly release

- [x] Separate build artifacts from publication; remove forced `dev` tag updates.
- [x] Build Linux packages and Windows installer artifacts with checksums and
  source identity; publish only explicit immutable version tags from `main`.
- [x] Limit write permission to the publication job and document rollback by a
  new version instead of replacing a release.

**DoD:** ordinary CI builds without release credentials; packages verify against
their manifests; invalid/off-main tags cannot publish; both build artifacts can
be downloaded; the first actual release remains a separately qualified action.

**Evidence:** [six successful qualification runs and verified packages](doc/AUDIT-2026-11-29.md#qualified-candidate-and-results).
The Windows installer was built and its bytes verified, not installed or run in
this audit. Release publication itself remains unexercised; no version tag or
published release was created. B3 remains open.

### B3. Qualify distributable packages

- [ ] Test extracted packages outside the build directory; document `ACKDIR`,
  platform availability, host dependencies, and Windows CP/M restrictions.
- [ ] Add license/source notices, reproducibility measurements, and a release
  checklist covering all advertised host/target/language cells.

**DoD:** install/relocation smoke tests pass on each advertised host; fresh build
hash differences are explained; no package relies on an undocumented staging
path; signed/attested provenance is added only with a tested verification route.

**Incremental progress:** the [Linux relocation gate passed](doc/REPAIRS-2026-11-29.md#verified-packages)
with 32 links and 16 expected-output executions across the four principal
languages. Linux archive license/source notices are included and verified.
macOS/Windows installation,
reproducible compiler-build measurements, and release publication remain open.

## Lane C — capability catalog and qualification (P1)

### C1. Define a small machine-readable capability schema

- [ ] Record language/dialect, backend, platform, ABI, integer/floating widths,
  object/executable format, runtime dependencies, and evidence status.
- [ ] Populate existing DOS86, CP/M, linux386, and linux68k routes first.
- [ ] Validate catalog references and generate documentation tables from it.

**DoD:** schema validation fails on inconsistent/missing evidence; each status is
one of planned, buildable, compile-qualified, execution-qualified, or limited;
evidence records exact revisions and flags; the catalog does not replace `ack`.

### C2. Generalize existing helpers without breaking receipt consumers

- [ ] Add explicit platform/language selection and deterministic artifact paths.
- [ ] Reuse provenance functions; version schemas and retain compatibility tests
  for the current Brickwright compile/execution receipt handoff.
- [ ] Separate compiler builds, compilation, linking, and execution commands.

**DoD:** current DOS/CP/M consumers still validate; stale or modified artifacts
are rejected; a failing cell stays failed; duplicate build drivers are avoided.

### C3. Expand runtime qualification one route at a time

- [ ] Run scalar/integer, strings, I/O, calling conventions, and library fixtures
  across all four languages, first on the existing qualified machines.
- [ ] Add a suitable DOS x87 execution route and diagnose BASIC floating tests;
  retain CP/M unsupported controls and overflow-limit documentation.
- [ ] Promote a consumer compiler pin only with fresh matching compiler/runtime
  evidence and the consumer's own regression gates.

**DoD:** acceptance, link, execution, and output outcomes remain independently
visible; all promoted cells have fresh receipts; old failures remain available;
compiler and emulator regressions are isolated by controlled comparisons.

## Lane D — corpus-driven language compatibility (P1/P2)

### D1. Make C corpus findings reproducible

- [ ] Preserve source/license inventories, content deduplication, toolchain pins,
  exact flags, and distinct failure categories in the companion research repo.
- [ ] Reduce each priority failure into a redistributable ACK regression.
- [ ] Add linking/execution samples instead of extrapolating from object success.

**DoD:** reported denominators can be regenerated; copyrighted/private sources
are not copied into ACK without rights; public minimized reproducers establish
the claimed compiler improvement and target scope.

### D2. Extend to Pascal, Modula-2, and ACK BASIC

- [ ] First document each implemented dialect, modules, and library assumptions.
- [ ] Pilot a small licensed corpus per language, then expand after triage works.
- [ ] Separate dialect mismatch, missing library, compiler defect, resource
  limit, runtime failure, and wrong observable result.

**DoD:** each language has an independently reproducible baseline and at least
one executed reference suite; unique source counts and stage outcomes remain
separate; regressions feed Lane A rather than inflate acceptance statistics.

## Lane E — WebAssembly-hosted compiler (P2; depends on B/C)

### E1. Inventory host assumptions and choose a pilot

- [ ] Map subprocess orchestration, filesystem/temp-file use, endianness,
  pointer/integer assumptions, memory, and licensing of required stages.
- [ ] Choose a Node/WASI or Emscripten pilot using one language and one existing
  retro target; keep output formats unchanged.

**DoD:** written stage map, bounded resource budget, reproducible host toolchain
pin, and an architecture decision for in-process stage dispatch versus workers;
no browser support claim based solely on compiling individual C sources.

### E2. Produce equivalent artifacts outside the browser

- [ ] Port the minimum stage chain and target runtime data into a deterministic
  virtual filesystem; provide cancellation and useful diagnostics.
- [ ] Compare pilot output/behavior with the native compiler on fixed fixtures.

**DoD:** Node/WASI builds and executes the pilot through the existing target
runner; expected differences are explained; provenance records the hosted
compiler and target runtime, and packaging is reproducible.

### E3. Browser workers and multi-language expansion

- [ ] Run compilation off the UI thread; set memory/time limits and download
  artifacts; provide a headless browser regression path.
- [ ] Add Pascal, Modula-2, and BASIC incrementally with their own runtime data.

**DoD:** each advertised language compiles locally in a browser worker, produces
an independently executable artifact, and passes diagnostics/cancellation tests;
offline behavior and supported browsers are measured, not assumed.

## Lane F — EM execution and WebAssembly output research (P3)

### F1. Select a separately scoped experiment

- [ ] Assess the historical EM interpreter against the EM instructions emitted
  by today's frontends; compare a maintained interpreter with a Wasm backend.
- [ ] Specify memory, integer widths, traps, floating behavior, calls, and I/O.

**DoD:** decision record with explicit supported instruction subset and ABI;
effort estimate and stop/go gate; no dependency imposed on Lane E's first ship.

### F2. Prove cross-language behavior

- [ ] Implement one route with integer/control-flow fixtures, then runtime I/O
  and floating features only as justified by the selected design.

**DoD:** programs from all four languages execute against independent expected
outputs; traps and unsupported features are explicit; browser/WASI host ABI and
security/resource boundaries are documented before productizing it.

## Lane G — additional machines and embedded platforms (P2/P3)

### G1. Survey existing backends before choosing ports

- [ ] Inventory existing 6502-family and 68000 work, including historical branches;
  identify maintained code, incomplete experiments, and usable runtime pieces.
- [ ] Produce separate feasibility notes for 6502/65C02, bare-metal 68000,
  RP2040, and RV32; distinguish RP2040's ARM core from the existing Raspberry Pi
  GPU target. Defer AVR/8051 until memory/ABI feasibility is measured.

**DoD:** each candidate has ISA/ABI, memory model, object/link route, startup,
runtime/library footprint, emulator/hardware test route, and estimated work;
select one pilot rather than committing to all boards at once.

### G2. Implement one end-to-end machine route

- [ ] Deliver code generator changes (if needed), platform description, linker
  layout, startup, console exit/traps, and integer runtime first.
- [ ] Add language runtimes and hardware peripherals in measured increments.

**DoD:** reproducible firmware/image with checksum, emulator evidence and at
least one real-board run for a hardware support claim; size/stack budgets and
unsupported features recorded; shared backend regressions stay green.

## Lane H — portable application and hardware contract (P2/P3)

### H1. Define the smallest cross-language ABI

- [ ] Specify fixed-width types, pointer/string ownership, error codes, calling
  convention, and capability discovery; prototype console and monotonic timing.
- [ ] Provide C, Pascal, Modula-2, and BASIC bindings with equivalent examples.

**DoD:** the same observable program works through four bindings on one hosted
and one retro route; ABI versioning and unavailable operations are explicit;
bindings do not assume that every language shares C's runtime initialization.

### H2. Add hardware/graphics capabilities by demonstrated demand

- [ ] Add GPIO and timing on the selected embedded pilot; canvas/turtle as
  optional higher-level facilities after the base contract is stable.

**DoD:** capabilities are discoverable; unsupported calls fail predictably;
latency/size costs measured; hardware tests and deterministic graphics oracles
exist before publishing those capabilities as supported.

## Milestones and promotion gates

| Milestone | Required steps | Exit evidence |
| --- | --- | --- |
| M0: reviewed foundation — complete | A1–A3, B1 | Audit fixes and plan on remote main; applicable CI green at `f0a71544`; closing documentation checked; remaining limits recorded |
| M1: usable native distribution | B2–B3, C1–C2 | Verified downloadable packages and catalog; install/relocation checks; controlled first release |
| M2: trustworthy language routes | C3, D1–D2 | Fresh stage-separated qualification and reproducible corpus baselines |
| M3: local browser compilation | E1–E3 | Worker-based four-language compiler producing verified retro artifacts |
| M4: one new machine and shared API | G1–G2, H1 | One qualified route and cross-language console/timing ABI |
| Research gates | F1–F2, H2 | Explicit decision records and separately tested capabilities |

Do not date-promise the research milestones before their feasibility steps.
Reassess ordering when audit/corpus failures reveal a shared correctness blocker.

## References

- [Historical upstream README](README) and [license](Copyright).
- [Existing integration plan and evidence](doc/BRICKWRIGHT-PLAN.md).
- [Preserved runtime repair evidence](https://github.com/CrispStrobe/brickwright-media-lab/tree/bdcaf0f729be9a041fedf1d04dbbe0f7e11d02d5/projects/ack/results/2026-11-29-runtime-repair).
- [ANSI C corpus companion](https://github.com/CrispStrobe/ansi-c-corpus) (access may be restricted).
- [Baseline Windows failure](https://github.com/CrispStrobe/ack/actions/runs/46304794124).
