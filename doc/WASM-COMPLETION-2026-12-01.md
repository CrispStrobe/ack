# Completing the maintained WASM matrix — 1 December 2026

## Current integration boundary

This continuation is tracked in [PR #68](https://github.com/CrispStrobe/ack/pull/68).
The candidate catalog currently contains **148 language/platform pairs on all
23 maintained targets**. Two independent fixtures at both optimization levels
require **592 native/hosted byte comparisons per JavaScript host**. These counts
are the advertised candidate, not a claim that the final combined package gate
has already passed. Every target now has a declared Occam profile; final combined qualification remains open.

| Language | Candidate destinations | Scope |
| --- | ---: | --- |
| C | 23 | Target-specific normal or constrained integer profile |
| Pascal | 23 | Target-specific normal or constrained integer profile |
| Modula-2 | 23 | Target-specific normal or constrained integer profile |
| ACK BASIC | 23 | Target-specific normal or constrained integer profile |
| Fortran 77 | 23 | Integer-only profiles on constrained targets; full I/O where measured |
| Occam 1 | 23 | Real target adapters, compact integer profiles and explicitly constrained V7 input |
| Algol 68S | 10 | Separate historical 2/4 and 4/4 compiler/runtime models |

The [machine-readable catalog](../wasm/targets.json) is authoritative for
languages, target identifiers, output extensions, profiles and restrictions.
A browser hosts ACK's real compiler stages; the result remains a native target
image. Only CP/M has the editor's separate application execution worker.

## Reconcile before extending

The working branch incorporates the earlier all-target PR #63 rather than
reimplementing it. Main through `173ae31b81929fd42b9bb3051ab92b97dbe1346e`
is reconciled, including the 8051 assembler/size/relocation work, VideoCore
PR #77, macro/documentation PRs #79/#80, floating/README PRs #82/#83 and
subsequently merged i51-hosting PR #81, macro PR #84, status PR #85 and
overview PRs #86/#87. The earlier
reconciliation through `f4f4dde7` changed ancestry only; the newer main adds
macro conversion and a README structure that is reconciled with current facts.

PR #77's `.dup` entry point remains an alias to the stronger byte-copy
implementation, including zero-length and large copies. The [PR #79 review](PR79-REVIEW-2026-12-01.md)
preserved three concrete macro defects before that PR was merged externally.
Those quoted-parameter, literal-bracket and unterminated-block failures are
repaired. The exact merged converter passes 67 reference images but only 7 of
27 independent controls; the repaired converter passes all 67 plus all 27,
including 17 exact-byte positive and ten diagnostic/no-artifact negative cases.
PR #84 subsequently contributed a missing-ENDIF rejection and two positive
reference fixtures. The final gate retains all earlier hashes and passes 68
ASEM references, one independently specified reference and 28 independent
controls. The existing native CI gate runs and retains this expanded
qualification.

The [PR #81/#83 review](PR81-PR83-REVIEW-2026-12-01.md) records exact heads,
overlap, a builder-interface failure, four redundant Pascal-buffer comparisons
and an independently demonstrated false-success condition in the proposed
shared-rejection gate. PR #81 then merged upstream during this review. Its public API and old build
command are now retained through [thin compatibility adapters](WASM-I51.md),
with bounded typed defines in the canonical request/driver path. One manifest,
stage loader, worker contract and offline inventory remain authoritative.
The compatibility gate requires 96 matrix comparisons plus 18 header/defines
positives per host, 46 independent API controls and actual demo/legacy-worker
wiring. The [independent API review](audit/2026-12-01/i51-api-lifecycle/README.md)
reproduced and repaired one-shot initialization cancellation and request-snapshot
failures; held HTTP controls require the interrupted
manifest response to close before release. Shared unexpected failures cannot
satisfy that gate. Per-target runtime
sharding remains a download-size follow-up, not a second compiler pipeline. PR #83's overview and corpus
links are incorporated with the current seven language families, 23 targets and
148-pair candidate boundaries; unverified historical counts are not restated
as current compiler results.

PR #87's i51/Z80 browser overview and guide link are retained in the current
README. Its earlier separate-package sizes, four-language scope and mixed
success/rejection counts are not substituted for this branch's unified
pipeline and strict positive comparisons. The [reconciliation record](audit/2026-12-01/reconciliation-pr87.json)
lists the two documentation-only paths and the retained main ancestry.

The [PR #82 integration review](PR82-INTEGRATION-REVIEW-2026-12-01.md) qualifies
the changed 8051 floating ABI in a private combined installation before its
incorporation. Both new assembly emitters use the existing buffered output
path; descriptors retain Fortran and compact Occam. A demonstrated defect in
subnormal comparisons is repaired to match the documented flush-to-zero
arithmetic policy. The focused result includes 40 successful programs, eight
deliberately wrong expectations and eight named capacity rejections, plus four
512-pair differential runs and six native assembly-placement controls. These
are scoped binary32 measurements, not complete IEEE conformance.

The maintained native/Wasm assembly gate now requires 75 cases, including exact
floating constants and operations inside the correct procedure. The final
package workflow also repeats 512 operand pairs at O0/O1 on both mcs51 and
stc12, retaining generated source, images, UART bytes, failures and identities.

Incremental commits are saved to the existing remote PR branch with a checked
expected head and no force rewrite. Historical component evidence retains its
original source and binary identities.

## Restored routes and defects found by execution

### Missing EM24 destination and compiler models

EM24 was already a maintained native destination, but absent from the WASM
catalog. That omission made the inventory gate fail before compilation. It now
has all seven source languages, and its distinct two-byte word/four-byte pointer
ABI selects the real `em_a68s24` frontend and matching initialization image.
MINIX68k uses the same Algol model. Other Algol destinations select the 4/4
image. The package builds and exports both real compiler models.

Occam is exported for EM24 and the compact EM host with real file/channel I/O.
The original UART-only EMVM remains a separate execution contract. Native and
hosted tests retain the full interpreter's diagnostics. For finite-input
instruction-log comparisons, both hosts receive preloaded input; separate
held-open-pipe gates test actual readiness rather than introducing a pipe-fill
race into exact instruction-count comparison.

### Shared runtime and backend repairs

| Repair | Independent component evidence |
| --- | --- |
| Modula-2 foreign `read`/`write` count and result widths | [46 execution controls](MODULA2-IO-WIDTHS-2026-12-01.md) on EM22/24/44; all 16 old EM24 cases fail; replacing only six Modula-2 files restores all passes |
| 8080 range checks and resumable traps | Fixed and dynamic signed ranges, preserved stack/frame, one-shot handlers, masks, direct traps and deliberately wrong expectations; CP/M and Z80 at both optimization levels |
| PowerPC narrow stores | [Controlled backend comparison](PPC-NARROW-STORES-2026-12-01.md): old backend fails independent byte/halfword oracles, repaired backend passes 80 comparisons and all 48 Occam runtime controls |
| EM24 Fortran exclusive file creation | [Six controlled cells](EM24-FORTRAN-FILES-2026-12-01.md): old OPEN failure, correct repaired files, and exact wrong-data rejection at both optimization levels |
| VideoCore duplicated blocks | 289 scalar instruction checks and 64 native links, including original PR #77 entry-point compatibility |

These component receipts are not substituted for final native/WASM package
qualification. Some were produced during integration with concurrent source
edits; their recorded installed-input and source hashes define the measured
boundary precisely.

### CP/M and VideoCore Occam

The [CP/M route](OCCAM-CPM-2026-12-01.md) passes 38 bounded CPU/BDOS executions:
process channels, binary console I/O, files, real held-open input readiness,
negative controls and explicit unavailable-clock rejection. The stronger gate
found BDOS function 6 returning its byte in A while ACK's call wrapper returns
HL. The emulator now maintains the same return convention as other BDOS calls.
A separate byte-authored public-worker control verifies NUL, 255, `Q` and an
empty poll without relying on compiler output as its own oracle.

CP/M keeps its 8.3 names and 128-byte file-record contract. `NOW` reports an
unavailable clock instead of treating the platform's constant-zero `time()` as
a working timer. No console EOF or physical-terminal behavior is fabricated.

The [VideoCore route](OCCAM-RPI-2026-12-01.md) uses actual UART polling and
terminal flags. An inverted input translation condition is repaired using
independent byte tables. The adapter passes 86 host protocol checks and 28 real
target links. This does not claim physical GPU execution or add a filesystem
to the firmware target.

### DOS, PC BIOS, Z80 and PDP V7 profiles

The [DOS adapter and libc repairs](OCCAM-DOS-2026-12-01.md) pass 56 complete
links and 64 executions in DOSBox-X, with CWSDPMI for DOS386. The gate reads
real DOS termination status and separately captures stdout/stderr. It tests
channel layout, complete language fixtures, files, raw/cooked console state,
partial-line readiness and negative controls. An independently provisioned
runtime replays the protocol cases. Classic DOSBox is explicitly rejected by
this gate because it reports mode changes without applying them and mishandles
NUL input; a looser oracle does not replace these behaviors.

The [PC, Z80 and V7 report](OCCAM-BARE-V7-2026-12-01.md) separates actual CPU
execution from host contract checks. PC console channels use real BIOS status
and input calls. Z80 benchmark input samples its port latch; there is no queue
emptiness or EOF signal, and unavailable terminal/timer requests fail explicitly.
PDP V7 input is restricted to regular files that also pass a seek check: devices
and pipes fail before any potentially blocking read. Its links and host ABI
checks do not establish V7 OS execution.

The new generic CPU matrix also exposed PC console `close()` always returning
EBADF, which broke normal Pascal output shutdown. PC and Z80 console descriptor
lifecycle now distinguishes open, closed and invalid descriptors. Existing
unsupported libc signal/clock APIs are not represented as a POSIX implementation;
Occam's unavailable-clock paths reject the operation explicitly.

### All five 8051 profiles

All five 8051 destinations now have a real compact Occam runtime with three
console channels, hardware UART readiness and explicit unavailable file/clock
behavior. The editor and matrix use independently checked integer and array
programs; both run at O0/O1 on all five CPU profiles, and a false arithmetic
expectation must report exit status 91. The small STC89/STC15W examples fit their
actual 8 KB flash and measured RAM layout. Larger console/coroutine fixtures
have separate capacity and execution receipts rather than being assumed to fit
because a link succeeded.

This restoration exposed a shared backend error: ordinary calls inferred their
argument count from the following stack adjustment. Occam retains a channel
argument across two calls, so that inference could keep a real argument out of
memory. Ordinary calls now materialize the required stack, while explicitly
known private register-argument helpers retain their ABI. A raw-EM regression
checks the retained argument independently of the Occam compiler, with old,
repaired and deliberately wrong-oracle execution cells. Hardware-stack snapshot
hooks also recognize the Occam scheduler's names as well as Modula-2's.

### Executable 8051 matrix examples

The [capacity review](I51-MATRIX-CAPACITY-2026-12-01.md) removes a remaining
execution blind spot. The earlier generic runner skipped all STC console
profiles. Direct execution finds ten inherited startup-capacity failures among
32 STC12/STC15 console cells, despite successful linking: STC12 M2/BASIC and the
larger STC15 BASIC fixture have static data above their main-stack top.

The catalog now selects the existing checked integer profiles for STC12
Modula-2/BASIC and STC15 BASIC. Independent preflights pass eight STC12 positives
and eight wrong expectations under the new ABI, plus twelve STC15 BASIC controls
under the earlier qualified ABI. C/Pascal on STC12 and C/Pascal/Modula-2 on STC15
retain the console profile. Tiny STC89/STC15W, Fortran and Occam profiles remain
explicit. The pair count stays 148. The final matrix requires CPU execution of
every advertised i51 fixture, and the maintained constrained-profile gate now
requires 104 positive/error cells; combined final-stage results remain separate
from these component receipts.

## Remaining unsupported language/model combinations

Every missing cell must have a concrete ABI, runtime-service or capacity
reason. The historical Algol sources explicitly provide 2/4 and 4/4 models;
the proposed 2/2 model was never implemented. Using an existing image on a 2/2
target would produce an incompatible pointer/layout ABI. VideoCore's four-byte
C double also conflicts with the runtime's required eight-byte REAL model.

These 13 Algol cells are the remaining exclusions: twelve targets use the
unimplemented 2/2 model, and VideoCore uses the incompatible REAL ABI. All 23
targets have real routes for the other six languages, with the explicit runtime
and capacity profiles above. This does not claim that arbitrary programs fit
small hardware or that absent operating-system services become available.

## Clean intermediate package: 8f173afe

The complete package built from clean source
`8f173afecb434760ba02de6788d02132a54f20b4` passes all **552 native and 552 Node
compilations**, **552 exact native/WASM byte comparisons**, and **576 target
executions** (288 from each compiler host). The other 264 execution cells per
host remain explicitly not-run where that intermediate gate had no qualified
runner. This is the earlier 138-pair catalog, before the final adapter/profile
promotions; it is not substituted for the final 592-cell gate per host.

The same clean package passes 37 native and 37 Node CP/M compiler cells with
77 compiler API controls, then 37 public CP/M worker applications and 64 worker
controls. The public signed-range companion passes all 14 native/WASM
compile-and-run comparisons. Its minimum-integer fixture computes the value
through a runtime parameter, avoiding an unrelated historical Pascal
constant-expression warning while preserving strict diagnostics and byte/output
oracles.

[The retained index](audit/2026-12-01/wasm-8f173afe/index.json) records the package
ZIP identity, manifest and compressed complete receipts. It clearly distinguishes
the clean compiler source from that narrow range-harness adjustment. The final
profile expansion and browser/CI delivery gates below still need their own
immutable package and receipts.

## Embedding fixture qualification repair

Clean compiler source `0a96a620e672061d4626ae38399950951fcfcb1d` built a
146-file package with manifest SHA-256
`d30979cb45a9b59d199f24458efe472f614cb1b88b8002a224536eaeb89105ca`.
The native, Node, Firefox and WebKit 592-cell matrices passed; Chromium's
matrix was still running when the following narrow repair was checkpointed.
Each completed matrix has 408 checked target executions and 184 explicit
not-run cells. The installed-runtime suite passed all 38 workflow steps.

The separate embedding consumer page still offered only five languages,
although its maintained harness correctly required all six CP/M languages.
Firefox therefore failed selecting Occam after five native-identical
downloads. WebKit first hit Playwright's independent five-second assertion
default while Fortran was compiling. A diagnostic against unchanged inputs,
using the already configured 30-second UI budget, completed Fortran with
native-identical bytes and then reproduced the missing Occam choice.

The repair adds the existing checked Occam example, option and display name.
Only the successful and deliberate-error compiler completion assertions use
the existing `--timeout` budget; cancellation still has its explicit
five-second bound. No compiler stage, runtime, packaged editor or output
oracle changes. A separate report correction derives the public CP/M
worker's control count from validated rows: the old summary said 63 although
each completed host recorded all 64 passing controls.

[Original failures and diagnostic evidence](audit/2026-12-01/embedding-repair/README.md)
retain their exact hashes and failure status. Repaired embedding and final
combined CI remain open at this checkpoint; earlier passing receipts are not
relabeled as results from a later revision.

## Combined qualification and delivery gates

- [ ] Freeze and remotely save the complete source, then build with the pinned
  Emscripten 4.0.23 compiler and record a clean source identity.
- [ ] Compare every advertised pair at O0/O1 in Node, Chromium, Firefox and
  WebKit against independent native artifacts; execute target images where a
  qualified CPU/OS/model runner exists.
- [ ] Run all installed-runtime, frontend, interpreter and backend regression
  controls against that same built installation.
- [ ] Exercise the public CP/M compiler and runner with all six CP/M languages,
  including exact output, cancellation, failure recovery and resource limits.
- [ ] Verify actual target downloads and cold-offline editor compilation/run
  in all three desktop engines.
- [ ] Finish applicable Linux/macOS/Windows and hosted CI before integration;
  then align `main` and `default` under the established guarded delivery policy.

Final receipts and exact source/package hashes are recorded here when those
checks complete. Mobile devices, embedded webviews, physical boards and complete
language conformance remain separately scoped measurements.
