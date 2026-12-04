# Retained W64 evidence — 2026-12-03

These packages retain the completed local evidence from the baseline, repairs, reviews, and final qualification. **The final paired run uses identical current harness/fixture inputs: the baseline passes 57/84 cells with 27 failures, and the repaired installed compiler passes 84/84 with zero failures.** The original 72/84 baseline and the failed 83/84 intermediate matrix remain unchanged in their separate historical archives. The completed register investigation and its targeted rebuild are retained separately as well.

Every file in each selected source directory is retained unchanged, including failed attempts, generated fixtures, expected outputs, observed outputs, diagnostic logs, assembly/object files, and executable images. The [machine-readable manifest](evidence-manifest.json) records archive SHA-256 values, counts, source roots, original source identities, exact reported statuses, and verification results. Original absolute paths in raw reports describe the execution environment; archive members use paths relative to `/workspace/scratch/b167394db561`.

## Packages and observed statuses

| Archive | Included evidence | Recorded result and scope |
| --- | --- | --- |
| [baseline-execution.tar.gz](baseline-execution.tar.gz) | Entire `w64-regressions-baseline`, including `harness-source` | **72/84 passed, 12 failed**. Shifts and division fail on both Linux386/Linux68K at O0/O1/O6. All 13 copied harness/support sources match the hashes recorded by the original run. Staged compiler fingerprints are in its qualification report. |
| [constant-diagnostics.tar.gz](constant-diagnostics.tar.gz) | Original and expanded baseline diagnostics; both initial fixed-platform runs; both `-with-deps` reruns | Original baseline: **52 failures / 135 checks**. Expanded baseline: **60 / 147**. Each initial fixed-platform run has two setup failures. Each corrected-environment run passes **147/147**: 48 expected frontend rejections, 97 acceptances, and two linked runtime checks. |
| [review-and-build.tar.gz](review-and-build.tar.gz) | Independent constant review; both process-cleanup directories; independent runtime review; eight existing build/execution logs; baseline staging fingerprint manifest; build configuration; post-ENOSPC EM24 failure record | Independent constants: **12 controls passed**. Diagnostic cleanup: **two controls passed**. Execution cleanup: **four before/after/normal/timeout observations qualified**, including the intentional late-write demonstration before the fix. Runtime checks are focused helper comparisons. Build successes and build failures are both preserved. |
| [intermediate-execution.tar.gz](intermediate-execution.tar.gz) | Entire `w64-regressions-fixed` as recorded at `f1557cc9` | **83/84 passed, one failed**. The Linux68K O6 division case exits with signal 11 (`returnCode: -11`). This is explicitly intermediate, regardless of the original directory name. |
| [existing-numeric.tar.gz](existing-numeric.tar.gz) | Entire `w64-existing-numeric`: selected runner, original source script, logs, artifacts, and selection/result JSON; fixture sources remain bound to the recorded Git revision | **36 numerical cells passed**, exit 0, no failures, plus **18 err/warn target checks on each of Linux386 and Linux68K**. Scope is the first numerical/integer-I/O section of `scripts/check-c-runtime.sh`, across both targets and default/O6; remaining platform sections were excluded as documented in `selection.json`. |
| [m68k-registers.tar.gz](m68k-registers.tar.gz) | Completed `w64-m68k-o6-crash` investigation and `w64-a2-preservation-build.log` | New call fixture: **3/6 baseline cells fail** (all three Linux68K optimization levels), then **6/6 pass** with repaired helper overrides. Direct register sentinels: **four expected before failures**, then **16/16 pass**. Includes original traces, minimal and full division comparisons, patch, source/object fingerprints, and the completed three-step root rebuild. This remains focused evidence, not the clean final matrix. |
| [paired-final-execution.tar.gz](paired-final-execution.tar.gz) | Entire final baseline and repaired execution directories, final existing-numeric rerun, completed final-source build log, and final execution log | **Same harness and same 84 fixture cells:** baseline **57/84**, repaired installed compiler **84/84**. All 27 baseline failures and all successful outputs are retained. The final numeric replay also passes **36/36**, plus **18 err/warn checks per target**. |
| [final-diagnostics.tar.gz](final-diagnostics.tar.gz) | Final Linux386/Linux68K diagnostic runs; root and independent process controls; independent Linux386 replay; injected cleanup-refusal control; original reviewer finding | Hardened harness: **147/147 per target**. Independent Linux386 replay: **147/147**. Two independent **3/3 POSIX process-control runs** pass. The injected refusal confirms bounded return and intentionally omitted unstable-output hashes. **No native Windows execution is claimed.** |

The previously retained [EM transport package](em-transport.tar.gz) and [its checksums](em-transport.sha256) remain separate. Its explanation is [W64-EM-TRANSPORT-2026-12-03.md](../../../W64-EM-TRANSPORT-2026-12-03.md). The existing [baseline-probes](baseline-probes/README.md) directory also remains separate.

## Source and build identities

The reports preserve source revision, tree, dirty status, tracked-diff hash, harness hashes, and compiler/staging fingerprints where the original runner recorded them. A caller-declared compiler revision remains labeled as caller-declared; packaging does not upgrade it into an independent source-to-binary attestation.

| Role | Revision | Tree / qualification detail |
| --- | --- | --- |
| Baseline compiler | `c0dd3410151a26ff5bafe4da09079b84b85b78c2` | Tree `ae13bae53761aa9f32036748df27efb419f86909`. The baseline manifest records the selected five-platform build and tool fingerprints. Execution report source metadata points at the baseline test worktree with only new untracked harness files; those exact harness files are included. |
| Original diagnostic harness | `cf8008685cc7bb94e16fedc6aced51555cb38da5` | Tree `b588e5ef9e48f25cc99cfba42f950a4af18a6c47`; declared compiler revision is the baseline above. |
| Expanded diagnostic harness | `00d57a02288bfde43ec0547e1a477a935f72c1c1` | Tree `38efff9503023a698fef60974f244d8b1cf68025`; declared compiler revision is the baseline above. |
| Independent constant review | `627d312f036383151f3b0521ce44b140d96c6534` | Tree `a613879799795fba9fc5088ee18b088f3edccaa4`, clean; frontend SHA-256 is retained in the report. |
| Fixed diagnostics, intermediate execution, existing numeric selection | `f1557cc9b18ce5276565e761c159518f77dffebe` | Tree `d10d667848303a3d6376f471d1960cefb059a17d` in the clean diagnostic/execution reports. Numeric selection separately binds the revision and copied source-script hash. This is the intermediate source identity, not an assertion about later fixes. |
| Final execution harness and repaired installed compiler | `45cbacd49f4b6756c353b312b39aa0d1b54ec79e` | Clean execution snapshot, tree `000f92932f9a73129784b9a54666251400e7dde3`. Remote commit `509b33c5bd66026336174cc39535e53ee80e3ac7` has the **same complete tree**, independently verified from both Git objects. The paired baseline compiler remains clean `c0dd3410` with its original staged inventory. |

The completed register repair was integrated as `3026a681ae37570552114e4c763b04abcd273d1a` (tree `90ed2d079353ba88f0a6438a3d5dba9cc61fd303`) before the three-step targeted rebuild. Its earlier probe reports retain their actual `f1557cc9` dirty-worktree identities and explicit helper overrides; the packaging manifest does not replace those with the later integration commit.

The two initial fixed diagnostic runs retain their real setup failures: the O0 run could not find `qemu-i386` or `qemu-m68k` on `PATH`; the O6 build could not load `libconfig.so.11` for `ego/il`. Their successful `-with-deps` reruns are distinct directories and reports. The initial failures have not been relabeled as compiler failures or discarded.

The independent runtime evidence contains nine baseline m68k observations, six observations using a separately linked `divrem8.o`, and three runs of the extended division/remainder fixture. These focused results show the baseline wrong quotients/shift and corrected division results; they do not represent a fully rebuilt execution matrix. Their original simple JSON arrays lack a complete source-tree/command attestation, and that limitation is preserved in the manifest.

## Final paired verification

The final pair is stored under `w64-regressions-baseline-final/` and `w64-regressions-final/`. Both reports bind the clean harness commit `45cbacd49f4b6756c353b312b39aa0d1b54ec79e`. The baseline compiler binds clean `c0dd3410151a26ff5bafe4da09079b84b85b78c2`; the repaired installed compiler binds the clean harness/compiler commit above. The corresponding remote commit is `509b33c5bd66026336174cc39535e53ee80e3ac7`, whose complete Git tree independently matches `000f92932f9a73129784b9a54666251400e7dde3`.

The independent packaging review checked all 13 harness/support-file hashes against the tested Git commit, compared all 84 per-cell source-hash maps and expected-output bytes between the two runs, verified every recorded command-output hash and hexadecimal copy, verified all 168 executable-image hashes, and recomputed every case outcome from its recorded return code and actual output. Each side's current installed staging was also checked against **all 220 recorded file hashes, lengths, and modes**. The baseline's complete inventory matches the original preserved baseline run. These checks do not rerun or modify the test results.

The final baseline failures are **six shift cells, six division cells, six expanded legacy shift cells, six expanded legacy division/remainder cells, and three live-pointer conversion/call cells**. Their total is **27**, leaving **57/84** passes. The repaired side has **zero failures and 84/84 passes**. The earlier **72/84** baseline used the original smaller inherited fixtures and earlier call coverage; it is retained as historical evidence and is not substituted for this same-input comparison.

The archive also retains `w64-existing-numeric-final/`, whose selection binds the same tested commit and copied source-script hash. It records **36 numerical passes**, exit 0, no failures, and **18 err/warn checks on each target**. The two retained logs are `ack/.obj/w64-final-45cbacd-build.log` (both requested build targets report no work to do) and `ack/.obj/w64-final-execution.log` (84/84). Their exact hashes are in the manifest. Earlier diagnostic runs remain attached to their original harness identities. Completed hardened-capture diagnostic replays are retained separately in `final-diagnostics.tar.gz`.

## Final diagnostics and process capture

`final-diagnostics.tar.gz` retains all files in `w64-constants-final-linux386`, `w64-constants-final-linux68k`, `w64-process-controls-final`, `w64-file-capture-cleanup-refusal`, `w64-file-capture-process-controls-final`, and `w64-file-capture-constants-linux386`, plus the original `w64-review-f1557cc9.json` review finding.

The root diagnostic runs use clean harness commit `d76258b4a20f72295d027a3ecdb0e83c182a0a5f`, tree `13736ec198c80843106474a58222b7e982855a69`; the publishing step identifies remote counterpart `a2cd0443871aa10e250c0d55e730fc952b3c06db`. The independent replay uses clean agent commit `4ccb05d49156f75c2c59dd9d7d6cc1894519e3e4`. Both Git blobs for `constant-errors.py` match the same recorded SHA-256, `a6fc454c8c5922fb17c701fafd6ed75b9154e44d7bfdb07a18a124d40ccef550`. Each diagnostic report separately declares the compiled source as `45cbacd49f4b6756c353b312b39aa0d1b54ec79e`; all 42 recorded compiler-file fingerprints in each of the three runs match the final 84-cell execution inventory.

Both root targets pass **147/147 checks** with stable compiler fingerprints. The independent Linux386 replay also passes **147/147**. Root and independent process-control runs each pass **3/3** normal/timeout/signaled-leader controls on **POSIX**. The cleanup-refusal injection returns after about 0.508 seconds, explicitly records unconfirmed cleanup and unstable capture, and omits the output hashes as required; its expected-failure observation is preserved unchanged. Hashes of those files as later immutable archive members do not imply that capture was stable when the command returned.

The static review record retains the Windows timeout/process-tree finding as **open at reviewed source `f1557cc9`**, along with its original limitation that Windows was not executed in that review. The later implementation and POSIX results are retained separately. This package makes **no native Windows execution claim**; later CI results require their own evidence.

## Preserved build history

`review-and-build.tar.gz` includes these existing files under `ack/.obj/`:

| File | Recorded ending / interpretation |
| --- | --- |
| `w64-baseline-build.log`, `w64-clean-build.log` | Completed 4403-step selected builds, followed by `ninja: no work to do`. |
| `w64-repaired-build.log` | Completed 3419-step rebuild, followed by `ninja: no work to do`. |
| `w64-final-source-build.log` | Both requested targets report no work to do. The filename is historical; it does not certify a future final execution matrix. |
| `w64-final-build.log`, `w64-guard-build-space-failure.log` | Retained failed build attempts with `No space left on device`. Both original files are included even where their contents duplicate. |
| `w64-combined-build.log` | Retained subcommand failure in the EM24 Algol bootstrap. |
| `w64-fixed-execution.log` | The same intermediate **83/84** matrix summarized above. |
| `w64-baseline-manifest.json` | Baseline source/tree, five selected platforms, exact build command, and staging file fingerprints. |
| `w64-build.mk` | The local build configuration used for the selected-platform build. |
| `w64-post-enospc-em24-failure.json` | Original EM24 failure record with source/tool hashes, artifacts, and failed bootstrap command. |

The baseline staged binaries are intentionally not duplicated in these archives. The baseline and execution manifests retain their fingerprints. The final paired run and numeric replay are now included under their actual source identities. Only completed evidence was copied, and no production source file was edited while creating these packages.

## Archive verification and extraction

From the repository root, verify all eight archive hashes and their complete member inventories:

```sh
python3 - <<'PY_VERIFY'
import hashlib, json, tarfile
from pathlib import Path
base = Path('doc/audit/2026-12-03/w64-integers')
manifest = json.loads((base / 'evidence-manifest.json').read_text())
for group in manifest['groups']:
    archive = base / group['archive']
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == group['sha256']
    rows = []
    with tarfile.open(archive, 'r:gz') as stream:
        members = stream.getmembers()
        assert len(members) == group['totalMembers']
        for member in members:
            if member.isfile():
                data = stream.extractfile(member).read()
                rows.append([member.name, len(data), hashlib.sha256(data).hexdigest()])
    rows.sort()
    inventory = (json.dumps(rows, ensure_ascii=True, separators=(',', ':')) + '\n').encode()
    assert len(rows) == group['regularFiles']
    assert hashlib.sha256(inventory).hexdigest() == group['regularFileInventorySha256']
    print(group['archive'], 'OK')
PY_VERIFY
```

Extract into a new evidence directory, not into a live compiler worktree. Member paths reproduce the original relative layout: for example, `baseline-execution.tar.gz` contains `w64-regressions-baseline/`, and the build package contains selected `ack/.obj/` evidence paths. Commands in the original reports require the recorded compiler/runtime dependencies to replay; packaging itself does not rerun or alter those results.

Archive creation sorts every member, normalizes ownership and permissions, sets all tar/gzip timestamps to zero, and omits the gzip filename. Each archive was generated twice and compared byte for byte. Every archived regular file was compared with the source, then all selected source memberships and contents were checked again for changes during packaging. The manifest records these checks and a SHA-256 inventory of every regular member.
