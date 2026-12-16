# Compiler diagnostics and host portability

Updated 14 December 2026.

HP-1 through HP-5 are complete. [Delivery history](../HISTORY.md#2026-12-12--inlining-c-diagnostics-and-loop-arithmetic)
records the revisions, commands and original failures. See the
[initialization review](HOST-INITIALIZATION-REVIEW.md) and
[compiler checks](HOST-DIAGNOSTICS.md). Follow the
[ACK execution rules](../PLAN.md#execution-rules) for the remaining work.

## HP-6. Host widths

[The first loop regressions](EGO-WORD-RECURRENCES.md) cover full EM22,
EM24 and EM44 and the i51 wrapping policy. The probes test the
compiler host ABI independently of the [target layouts](TARGET-DATA-MODELS.md).

- [x] Reproduce the two signed archive shifts and the LP64 name-offset
  failure at 2 GiB. Exercise the shared word arithmetic, host types,
  82 bytes of disk fields and explicit range diagnostics on Linux and
  wasm32. See [#297](https://github.com/CrispStrobe/ack/pull/297).
- [x] Exercise multi-section names, null names and padded archive seeks
  in [#302](https://github.com/CrispStrobe/ack/pull/302) under fatal
  UBSan on Linux and wasm32. Exercise [32-bit pointer differences](https://github.com/CrispStrobe/ack/pull/301)
  on full EM22 and the two compact runners. See the
  [follow-up results](audit/2026-12-12/host-followup.json).
- [x] Run both probes on Windows x64 and macOS arm64 and x86-64.
  The [native reports](audit/2026-12-12/host-widths-ci.json) confirm
  the LLP64 and LP64 layouts. Windows and wasm32 agree on each range
  diagnostic. All five configurations agree on the field bytes and
  both symbol displays. See [scope and limits](../HISTORY.md#2026-12-12--native-host-widths-and-compact-vm-integration).
- [x] Compare the in-memory and file-backed linker paths on Linux,
  Windows, both Macs and wasm32. [#308](https://github.com/CrispStrobe/ack/actions/runs/48974883519)
  passed 118 byte-exact links and 12 refusals on each host.
- [x] Check archive traversal and ranlib output on the same five hosts.
  [#322 and #326](../HISTORY.md#2026-12-12--archive-indexes-on-five-hosts)
  passed both padding conventions, exact output bytes and preservation
  of the original archive on five refused rewrites.
- [x] Check the classic image writers on the five host profiles in
  [#334](https://github.com/CrispStrobe/ack/pull/334). An image spanning
  the top of the 32-bit address space could previously put data at zero.
  All five verified ZIP receipts agree on 57 cases each; see the
  [completed five-host audit](audit/2026-12-12/host-images-five-hosts.json).
- [x] Qualify the separate [EGO compact-library reader](HOST-WIDTHS.md#ego-compact-libraries)
  on all five host profiles. Signed header decoding, checked member extents,
  stable EOF and message strings passed the local LP64/wasm32 probes and
  installed optimized-program checks. The [audit](audit/2026-12-12/ego-archive.json)
  keeps the component build separate from hosted SDK qualification.
  [#345](https://github.com/CrispStrobe/ack/pull/345) is merged after its
  full push build passed. The [completed five-host audit](audit/2026-12-13/ego-five-hosts.json)
  verifies each ZIP and 84 cases per host, including Apple Silicon.
  All 83 host-independent cases match; the large-member refusal keeps the
  expected LP64/long32 diagnostic difference. Linux and wasm32 used sanitizers.
- [x] Qualify the 6502 `a65lod` option and HEX corrections in
  [#350](https://github.com/CrispStrobe/ack/pull/350), merged at `1e160f37`.
  The [five-host audit](audit/2026-12-13/a65lod-five-hosts.json) verifies
  114 matching image cases per host, including 57 converter cases. Linux
  and wasm32 used fatal UBSan; the actual installed Linux SDK also passes
  the 57 converter cases. The first Wasm probe exposed a bare-hex-prefix
  libc difference, corrected by explicit digit validation. Preserve the
  16-bit window limits, strict numeric parsing and refusal before replacing
  an existing output file. The broader unchecked-conversion audit stays open.
- [x] Qualify the `aslod` flat/i51 limit correction on all five host profiles
  and the full Linux SDK. [#351](https://github.com/CrispStrobe/ack/pull/351)
  merged at `1172fc86` after the exact head passed all 120 full push CI steps.
  The [profile acceptance](audit/2026-12-13/aslod-profile-acceptance.json)
  verifies identical 139-case results across the actual Linux SDK, local
  Linux fatal UBSan, Windows LLP64, both Macs and wasm32. The
  [downloaded SDK audit](audit/2026-12-13/aslod-installed-hosted.json) also
  passes all 45 i51 RAM-boundary cases and five platform contracts.
  The [completed hosted matrix](audit/2026-12-13/aslod-five-hosts-complete.json)
  verifies all five ZIP digests and 695 matching checks, including the final
  Linux fatal-UBSan job. The [focused regression](../scripts/test-aslod.py)
  covers strict numeric limits, unsigned disk decoding, widened section and
  image arithmetic, alignment padding and preserved valid binary/HEX bytes.
  Preserve the [documented scope](HOST-WIDTHS.md#flat-and-i51-image-limits),
  the independent valid-layout comparison and the predecessor failures.
- [ ] Keep auditing unchecked conversions between host pointers, file
  positions and target constants outside the tested object I/O and EGO
  paths. Preserve the existing [EM44W contract](WIDE-MODEL-TASKS.md).
- [x] Correct and qualify [exact object-size totals](HOST-WIDTHS.md#object-size-totals)
  on the available profiles. [#376](https://github.com/CrispStrobe/ack/pull/376)
  merged at `fa73ddde` after all 128 full push steps. The
  [qualification](audit/2026-12-14/asize-qualification/README.md) retains 13
  exact outputs per profile, eight reproduced original ILP32 failures, four
  successful host profiles and a fresh downloaded Linux SDK tool replay.
  The Apple Silicon job was cancelled without an assigned runner or executed
  steps; that host observation is still pending. This is a reporting correction, outside
  the fixed `891e676b` release candidate and the remaining conversion audit.
- [x] Qualify the [ELF32 converter correction](HOST-WIDTHS.md#elf32-field-and-segment-limits).
  The [local preflight](audit/2026-12-13/aelflod-preflight.json) passes 144
  byte/diagnostic cases under fatal UBSan, reproduces eight predecessor
  failures and retains nine clean original/current conversions from actual
  ACK compiler outputs. [#353](https://github.com/CrispStrobe/ack/pull/353)
  merged at `b03cb7a6` after exact head `4b2a418f` passed all 122 full push
  CI steps, the [five-host audit](audit/2026-12-13/aelflod-five-hosts.json)
  verified 720 matching checks, and the [actual installed Linux SDK](audit/2026-12-13/aelflod-installed-sdk.json)
  passed a fresh 144-case replay. Linux and wasm32 used fatal UBSan.
  Preserve the checked field widths, section/segment limits and destination
  behavior; complete object metadata validation remains outside this increment.
- [x] Qualify the [AVR flash converter correction](HOST-WIDTHS.md#avr-flash-conversion).
  [#355](https://github.com/CrispStrobe/ack/pull/355) merged at `457a003f`
  after exact head `0e54f40b` passed all 124 full push CI steps. The
  [five-host audit](audit/2026-12-13/aihexlod-five-hosts.json) verifies
  235 checks on Linux LP64, Windows LLP64, both Macs and wasm32; 46 common
  dictionaries agree, with one intentional file-offset difference.
  The [actual installed Linux SDK](audit/2026-12-13/aihexlod-installed-sdk.json)
  passes a fresh 48-case replay, matching hosted and local fatal-UBSan
  observations. The [original preflight](audit/2026-12-13/aihexlod-preflight.json)
  retains predecessor failures and valid-byte controls. Preserve the existing
  base-zero flash convention; this does not add AVR SRAM initialization.

- [x] Qualify the [PE32 converter correction](HOST-WIDTHS.md#pe32-windows-images).
  [#359](https://github.com/CrispStrobe/ack/pull/359) merged at `f17f98d7`
  after final head `720a039e` passed all 126 full push Linux steps.
  The [five-host audit](audit/2026-12-13/apelod-five-hosts.json) verifies 73
  cases per host (365 total), with one expected LP64/long32 extent diagnostic
  difference. Linux and wasm32 use fatal UBSan. The [actual installed Linux SDK](audit/2026-12-13/apelod-installed-sdk.json)
  passes 74 cases, matching hosted installed and sanitizer observations;
  six predecessor controls retain old failures and unchanged valid bytes.
  All [13 native Windows programs](audit/2026-12-13/apelod-windows-target.json)
  match immutable output/status expectations. Preserve checked layout limits,
  section file offsets, output protection, alias refusal and seekable temporary
  files for standard streams. The [local real-input comparison](audit/2026-12-13/apelod-real-inputs.json)
  retains 13 byte-identical old/current PE images without claiming local
  Windows execution. This increment is outside the frozen `31da8062` SDK.



## HP-7. Emitted code on different hosts

The [original sample](../HISTORY.md#linux-and-wasm-sample-for-hp-7)
compared linked images. The [new comparison](https://github.com/CrispStrobe/ack/pull/299)
starts at compact EM. It checks every applicable stage through the final
image using one set of target files. The separate [ctype fix](https://github.com/CrispStrobe/ack/pull/296)
addresses differing original libraries.

- [x] Build C twice on Linux x86-64 and Wasm in Node, Chromium, Firefox
  and WebKit for EM44 and CP/M at levels 0 and 1. Compare intermediates,
  original images, stdout, stderr and exit status. Preserve changed-object,
  truncated-EM, missing-EM and partial-build controls. See the
  [combined results](audit/2026-12-12/host-repro-combined.json).
- [x] Rebuild the scoped Linux and Wasm compilers on the combined tree
  with [#296](https://github.com/CrispStrobe/ack/pull/296) merged. Check
  all 18 stage hashes against the earlier run. Exercise [reference validation](https://github.com/CrispStrobe/ack/pull/303)
  including a missing browser, a damaged image and an incomplete reference.
  [Follow-up results](audit/2026-12-12/host-followup.json) record the
  source trees, raw archive hashes and measured execution results.
- [x] Rebuild merged compiler `31994b83` for EM44 and CP/M and compare
  C, Pascal and Modula-2 across five compiler hosts at levels 0 and 1.
  Repeat the native Linux builds at levels 2 through 4, checking both
  EGO intermediates. Verify all 18 target libraries against a second
  build and the Wasm package. See the [merged replay](audit/2026-12-12/host-main.json)
  and its [scope](../HISTORY.md#2026-12-12--merged-compiler-replay).
- [x] Compare both macOS architectures and Windows x64 with the
  same Linux reference. The [three-language run](https://github.com/CrispStrobe/ack/actions/runs/48962263987)
  passed on all four jobs. Each Mac covered EM44 and CP/M. Windows
  covered EM44 with shared target data. The stock Windows build omits
  CP/M. See the [artifact hashes](audit/2026-12-12/host-native.json).
- [x] Require all 18 [runtime inputs](https://github.com/CrispStrobe/ack/pull/306)
  and reject duplicate JSON keys and incorrect field types. Both
  [four-job runs](../HISTORY.md#2026-12-12--runtime-inventories-and-package-checks)
  passed on the branch and PR.
- [x] Reconstruct [downloaded reports](https://github.com/CrispStrobe/ack/pull/313)
  and check [decoded file contents](https://github.com/CrispStrobe/ack/pull/314).
  Each [PR run](audit/2026-12-12/host-checks.json) recorded 1,086 file
  comparisons and 285 image reruns on the three native consumers.
- [x] Verify [saved receipts](../HISTORY.md#2026-12-12--saved-replay-receipts)
  against all six summary hashes per native consumer. The [downloaded
  PR results](audit/2026-12-12/hp7-receipts.json) include the Linux
  reference and identify the revision used in each comparison.
- [x] Recheck Linux, Intel Mac and Windows at [integrated main](https://github.com/CrispStrobe/ack/actions/runs/49006738332).
  The [archive and summary hashes](audit/2026-12-12/hp7-integrated.json)
  cover 1,230 comparisons and 327 reruns. Linux used a local receipt.
- [x] Integrate [#335](https://github.com/CrispStrobe/ack/pull/335) with an
  independently replayable Linux receipt produced in CI. The
  [current Linux, Intel Mac and Windows replay](audit/2026-12-12/hp7-current-consumers.json)
  passed 1,230 comparisons and 327 executions with all saved receipts present.
- [x] Replay the successful Apple Silicon retry, job `150813848429`, against
  the same Linux reference using `--require-audit --rerun`. The [completed
  four-native-host set](audit/2026-12-13/hp7-four-consumers.json) covers 1,698
  comparisons and 441 image executions at checkout `01ed30f4`. The fresh Linux
  and Apple Silicon replay accounts for 1,080 comparisons and 270 executions;
  both receipts are byte-identical to their CI originals. Intel Mac and Windows
  retain their earlier verified receipts. This closes the scoped consumer replay,
  without qualifying later compiler revisions or Windows CP/M.

A differing instruction, relocation, data byte or image fails the gate.
Only archive header dates, ownership and mode may be normalized when
examining original library inputs. Preserve both hashes in that case.

## Source and license

Manoel Trapier (Godzil) identified the [EGO initialization issue](https://github.com/Godzil/ack/commit/0f10f91839aa42dfc97bbc92a4178601f4a5dffe)
and added [standalone preprocessor support](https://github.com/Godzil/ack/commit/b31c94cf32c0c859a36198fd7c745c80c6cc2f15)
in 2013. The [optimizer license](https://github.com/Godzil/ack/blob/0f10f91839aa42dfc97bbc92a4178601f4a5dffe/LICENSE)
and [preprocessor license](https://github.com/Godzil/ack/blob/b31c94cf32c0c859a36198fd7c745c80c6cc2f15/LICENSE)
are byte-identical to [ACK's original notice at 2e36ef84](https://github.com/CrispStrobe/ack/blob/2e36ef84d607c80a5312b22352789178396e3f30/Copyright).
The [current distribution notice](../Copyright) also credits Trapier.
All eleven touched files point to that notice. The [fork README](https://github.com/Godzil/ack/blob/0f10f91839aa42dfc97bbc92a4178601f4a5dffe/README)
credits Trapier and describes the BSD-style terms.

These terms allow selective adaptation without a clean-room procedure.
The adapted code credits the originating commits. Retain the applicable
notices, including © 2013 Manoel Trapier, the conditions and disclaimer in
source. Reproduce them in binary distribution materials. Do not use the
university's, authors' or contributors' names for endorsement without prior
written permission. This review covers the two linked changes only.
