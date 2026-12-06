# ACK delivery history

Completed ACK work with source-bound evidence. [PLAN.md](PLAN.md) is the
forward plan; this file records what has been delivered. Dates and revisions
are the original checkpoints. Later changes do not retroactively qualify an
earlier receipt. Full narratives and per-run data remain in the linked audit
documents and in `git log -- PLAN.md`.

## 2026-12-06 — Full EM signed right shift qualification

- [#187](https://github.com/CrispStrobe/ack/pull/187) qualified `SRI 8` and
  repaired a compact optimizer error that could replace a shift count with
  a different data label's value. At `9deb5e63`, Linux x86-64 and i386
  produced the same 135 images. The native driver passed 90 runs and Node,
  Chromium, Firefox and WebKit each executed the 90 EM22/EM44 images.
  [Reproduction and per-host evidence](doc/audit/2026-12-06/em64-sri/README.md).

## 2026-12-05 — unsigned 64-bit EM shifts

Full EM executes `SLU 8` and `SRU 8` on EM22, EM24 and EM44. Both EM
optimizers preserve eight-byte shifts that could lose high bits during
constant folding. The [qualification](doc/audit/2026-12-05/w64-logical-shifts/README.md)
records raw-byte results for every defined count, predecessor refusals and
host coverage. [PR #181](https://github.com/CrispStrobe/ack/pull/181).

## 2026-12-05 — Pascal EM44 handoff and source stepping

- **Released EM44 Pascal package qualified.** Release `734ac299` compiles and
  runs the CrispLib checksum Pascal source offline in Chromium after a
  disconnected restart. Native Linux x86-64, Node and Chromium produce the
  same linked bytes per input; the interpreter prints exactly `10673` and
  `14736`. The CRC provider adds 556 linked bytes over the signature-matched
  stub. Evidence: [receipt](doc/audit/2026-12-05/pascal-em44/released-standalone.md),
  [machine-readable data](doc/audit/2026-12-05/pascal-em44/released-standalone.json).
- **Eight-byte rotates in full EM.** At `5be0d4c8`, `ROL 8` and `ROR 8`
  passed on EM22, EM24 and EM44. Both optimizers preserve width traps and
  the sign of a folded target word. The two native host builds produced 204
  byte-identical images. Four public Wasm hosts replayed the EM22/44 images
  and refused EM24. [Evidence and reproduction](doc/audit/2026-12-05/em64-rotates/README.md).
- **SC06 source-line stops delivered.** `em_int` stops on LIN/FIL events for
  breakpoints and stepping; the Wasm compiler accepts `lineNumbers` and emits
  `ack -NL`. The external-EM fixture covers C source stops, code on every
  line, and explicit rejection of the option for external EM. PR
  [#174](https://github.com/CrispStrobe/ack/pull/174), head `317e68128`.
- **Pascal supplier plan reconciled.** PR
  [#170](https://github.com/CrispStrobe/ack/pull/170) records the released
  EM44 evidence and the C89-provider handoff; the C89 provider itself remains
  open in PLAN.md.
- **Signed eight-byte integer operations in full EM.** At `ec9616a`, native
  EM22, EM24 and EM44 execute `ADI 8`, `SBI 8` and `NGI 8` with checked
  overflow and masked wraparound. Each host ABI passed the 232-check signed
  suite, including 27 refusals on the preceding interpreter. The optimized
  output preserves the first guest trap in all 23 targeted programs. Node,
  Chromium, Firefox and WebKit each executed 144 EM22/EM44 images and
  refused all 60 EM24 inputs at the public API boundary.
  [Qualification data](doc/audit/2026-12-05/em64-signed/qualification.json) and
  [reproduction commands](tests/wide-integers/README.md#full-em-signed-addition-subtraction-and-negation).
- **Consumer baseline.** Native ACK SDK `734ac299` compiled both Pascal
  providers for EM22, EM44, Linux i386, CP/M and DOS86 in CrispLib's
  [CRC-16 qualification](https://github.com/CrispStrobe/CrispLib/blob/main/docs/ack-crc16.md).

## 2026-12-05 — unsigned integer conversion in full EM

Full EM zero-extends and truncates unsigned values at two, four and eight
bytes, subject to the model's word size. Both compact optimizers retain traps
for unsupported widths. Linux x86-64 executed 168 linked fixtures on EM22,
EM24 and EM44. The predecessor refused all 39 wide-conversion fixtures.
[Qualification and reproduction](doc/EM64-UNSIGNED-CONVERSIONS.md) ·
[PR #182](https://github.com/CrispStrobe/ack/pull/182).

## 2026-12-04 — integrated batch: driver, mixed links, budget, runners

Merged through PR [#168](https://github.com/CrispStrobe/ack/pull/168),
two-parent commit `85c8e414`.

| Delivered | Evidence |
| --- | --- |
| Driver selects genuine level zero for explicit `-O0`; native mixed C/EM links pass in both orders on EM22, EM44, Linux i386, CP/M, pc86 and DOS | [#165](https://github.com/CrispStrobe/ack/pull/165), [#164](https://github.com/CrispStrobe/ack/pull/164) |
| Instruction count and next EM byte offset on an instruction-budget stop | [#166](https://github.com/CrispStrobe/ack/pull/166), `734ac299` |
| Reduced external-EM compiler package | [#167](https://github.com/CrispStrobe/ack/pull/167) |
| Standalone Linux/Wasm full-EM runners with integrity checks and five-host replay | [#169](https://github.com/CrispStrobe/ack/pull/169), [guide](doc/FULL-EM-RUNNER.md) |
| i51 round six: 407 retained firmware executions and 100 fresh guest runs | [receipt](https://github.com/CrispStrobe/ack/blob/776f13564f080858a53f2c311ef9777c408edc18/doc/audit/2026-12-04/i51-round-six/batch-52a30d27/README.md) |
| MINIX68K native C pilot: four guest results, 29 controls, readable EM bypassing `opt` at `-O0` | [receipt](https://github.com/CrispStrobe/ack/blob/67bcc144686358c2b317243bf6f1a488240da84d/doc/audit/2026-12-04/minix68k-driver-selection/README.md#hosted-linux-compiler-and-guest-replay-at-52a30d27) |
| W64-1 installed `EIDIVZ` handlers: masked divisor, one-shot reset, reinstall and `RTT` stack recovery | [receipt](https://github.com/CrispStrobe/ack/blob/8213899be4ab7b547084c7f64681e6a81d82ca83/doc/audit/2026-12-04/w64-installed-traps/README.md) |
| Exact64 candidate: initializers, comparisons, unsigned arithmetic, storage models | [EM64 continuation](doc/EM64-QUALIFICATION-2026-12-04.md) |

The [combined-source replay](https://github.com/CrispStrobe/ack/tree/85ff56357d4283d1d6e68e2af95bdc4266e1463e/doc/audit/2026-12-04/standalone-em-runner/combined-85c8e414)
covers mixed C/EM at both optimizer levels and the first Cowgol and compact
CrispBASIC programs on native Linux, Node, Chromium, Firefox and WebKit.

## 2026-12-03 — DOS matrices, target models, external EM

- **DOS86 matrix delivered.** Source `7da0314f` passes all applicable CI and
  independent source/package/raw-execution audits. Every full host records 432
  checked executions and 160 explicit exclusions; all 24 DOS86 cells execute
  with strict guest status/output. PR #125 merged as `5c3d21e9`.
  [Report](doc/WASM-DOS-MATRIX-2026-12-03.md),
  [delivery review](doc/audit/2026-12-03/dos86-matrix/delivery-review/completed-delivery.json).
- **DOS386 matrix delivered.** Source `51c3e61b` passes five applicable CI
  jobs and the independent original-artifact audit: 460 checked executions and
  132 exclusions per full host, plus portable full retained replay of 24,476
  files. PR #126 merged as `ea20570b`.
  [Plan](doc/WASM-DOS386-MATRIX-PLAN.md),
  [delivery review](doc/audit/2026-12-03/dos386-matrix/delivery-review/completed-delivery.json).
- **Declared data models delivered.** The adapter projects EM word/pointer
  sizes and default C widths/alignments from all 23 descriptors, exports
  versioned package metadata and generates a checked reference table. Fresh
  `08dbcd67` and later checkpoints pass metadata, mismatch and layout controls.
  [Report](doc/TARGET-DATA-MODELS.md).
- **External EM routes merged.** #130 defines the native EM44/C contract;
  #133/#135 add the public `.e`/`.k` API, full runner and publication checks;
  #137/#140 extend native/Wasm EM22 and CP/M; #141 adds native pc86; #144 adds
  Wasm compilation to PC86 boot images; #138 adds instruction budgeting.
  [Contract](doc/EXTERNAL-EM.md).
- **Exact64 transport and arithmetic.** #134 fixes native C integer
  diagnostics and existing Linux i386/m68020 paths; #149 adds exact I8/U8
  initializer transport and CMI8/CMU8 comparisons; #151 adds
  ADU8/SBU8/MLU8/DVU8/RMU8 with independent integer/raw-byte oracles.
  [Boundaries](doc/W64-INTEGER-BOUNDARIES-2026-12-03.md),
  [values](doc/EM64-VALUES-2026-12-03.md),
  [unsigned](doc/EM64-UNSIGNED-2026-12-03.md).

## 2026-12-02 — Wasm runtime and archive delivery

- PR #121 qualified at `d2da1324`; PR #122 merged as `4c9ee7a2`; documentation
  PR #123 completed guarded `main`/`default` alignment at observed checkpoint
  `4d6f67e0`.
- All 7,995 implementation entries belong to qualified source `4c9ee7a2`; the
  reviewed merge tree is `fbef38a7`.
- Intel macOS, Linux, Windows, numerical and consumer gates pass; the Windows
  installer bytes and the source-addressed Wasm release are independently
  audited. Two arm64 attempts failed before runner assignment and remain
  preserved; they are not passes.
- [Delivery record](doc/WASM-DELIVERY-2026-12-02.md),
  [archive-order report](doc/WASM-ARCHIVE-ORDER-2026-12-02.md),
  [delivery receipt](doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/completed-delivery.json).

## 2026-12-01 — 148-pair package, MIPS, EM libraries

- **Complete hosted matrix.** Clean `4d9cb494` covers 148 language/platform
  pairs across 23 maintained targets, including EM24. Node, Chromium, Firefox
  and WebKit each pass 592 native-byte comparisons and 408 checked executions,
  with 184 explicitly unexecuted cells per host. Package, embedding and offline
  gates are independently verified.
  [Completion report](doc/WASM-COMPLETION-2026-12-01.md).
- **MIPS reproducibility.** Clean `8df61430` passes deterministic assembler
  table controls, 31 builder tests, 23 target build-graph checks and 28
  Linux MIPS native/Node comparisons. PR #93 adds a single-target gate and a
  Windows tree-lookup repair.
  [Report](doc/WASM-MIPS-REPRODUCIBILITY-2026-12-01.md).
- **Main reconciliation.** Main through PR #94 is preserved in `5927b059`.
  The combined package at `c8d8746c` passes 592 native/Node comparisons and
  408 checked executions per host. PR #96 merged at `f3c8709f` and was
  reconciled into the canonical branch at `52d10674`.
- **EM library gates.** PR #105 fixes source metadata and archive padding;
  PR #108 fixes process-group cleanup in the regeneration harness. The
  permanent regeneration gate is wired into CI.
  [Libraries](doc/WASM-EM-LIBRARIES-2026-12-01.md),
  [process cleanup](doc/WASM-REBUILD-PROCESS-CLEANUP-2026-12-01.md).
- **CP/M and activity.** The [CP/M runner](doc/WASM-CPM-RUNNER-2026-11-30.md)
  is integrated; [measured i51 RAM profiles](doc/I51-MATRIX-CAPACITY-2026-12-01.md)
  replace unexecutable examples, and every i51 fixture now requires execution.

## 2026-11-30 — CP/M execution, offline, four languages, integer I/O

- **CP/M worker and editor Run.** Clean `0317e3c3` passes compiler, four-host
  execution and cold-offline gates: 116 application executions, 252 runner
  controls and 21 cold-offline editor executions. PR #57 merged as `bb92962b`.
  [Report](doc/WASM-CPM-RUNNER-2026-11-30.md).
- **Offline package lifecycle.** Verified caching, interrupted-download and
  damaged-cache repair, update isolation and a cold-browser gate with the HTTP
  origin stopped. [Report](doc/WASM-OFFLINE-2026-11-30.md).
- **Four-language hosted compiler.** Integrated main `92e02dc9` passes the
  29-cell/62-control suite in Node and Chromium and the editor gate in
  Chromium, Firefox and WebKit. [Report](doc/WASM-LANGUAGES-2026-11-30.md).
- **IEEE constants and signed zero.** All six workflows pass at `ed1c6d4c`;
  explicit quiet NaNs, signed infinities, signed zero and nearest-even byte
  emission are qualified on linux386/linux68k.
  [Report](doc/IEEE-CONSTANTS-2026-11-30.md).
- **Integer `scanf`.** The 512-character field limit is removed with streaming
  collection, width/count/`%n` accounting and unread-byte checks. All six
  workflows pass at `3c045fa4` (later combined `7b60771b`).
  [Report](doc/SCANF-INTEGER-FIELDS-2026-11-30.md).
- **Integer `printf`.** The 128-digit precision limit and signed `LONG_MIN`
  negation are removed. All six workflows pass at `eb8c7e668`.
  [Report](doc/INTEGER-PRINTF-2026-11-30.md).

## 2026-11-29 — foundation audit and native distribution controls

- Starting fork head `e1fe53f9`, 32 commits beyond upstream `f735f094`; all
  12 fork PRs and the historical branch inventory are accounted for.
  [Audit ledger](doc/AUDIT-2026-11-29.md),
  [branch inventory](doc/audit/2026-11-29/branch-inventory.json).
- A1–A3 and B1 complete at `f0a71544`: inventory, numeric/frontend audit,
  trustworthy bounded gates, README and documentation entry points.
- A5 complete: host temporary-file failures are bounded and actionable; the
  Linux archive passes 32 relocated links and 16 output-checked executions.
  [Repairs](doc/REPAIRS-2026-11-29.md).
- B2 complete: nightly mutation and forced `dev` updates removed; Linux
  packages and Windows installer artifacts build with checksums and source
  identity; publication is limited to explicit immutable tags.

## Closed task IDs

| Task | Closed scope |
| --- | --- |
| A1–A3 | Baseline inventory, compiler/runtime audit, bounded regression gates |
| A4 | Decimal conversion, scoped IEEE constants/signed zero, scoped integer `scanf`/`printf` |
| A5 | Host temporary-file and package-relocation repairs |
| B1–B2 | Documentation entry points, immutable release workflow |
| C1 (partial) | Versioned target data-model adapter and generated reference table |
| E1–E4 | Wasm stage map, native-identical artifacts, browser workers, CP/M execution |
| E5 (partial) | 148-pair matrix plus DOS86 and DOS386 execution matrices |
| F1 (bounded) | Native/Wasm external EM22/EM44 ingress, mixed links, budget and full runner |
| F2 (bounded) | Cowgol and compact CrispBASIC EM44 pilots |
| F4 (partial) | Exact64 initializers, comparisons, unsigned arithmetic, installed traps |
| M0, M3 | Reviewed foundation; hosted compiler and DOS execution qualified |

Residual items from these task IDs are listed as open work in
[PLAN.md](PLAN.md). In particular: broader A4 integer/floating I/O edges,
native package qualification (B3), the complete C1 catalog, mobile/webviews,
full MINIX68K execution, signed/shifted/converted exact64 operations, wide
addresses and native64 outputs.
