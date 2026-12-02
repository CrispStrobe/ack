# Windows installer and native-host checkpoint — 2 December 2026

**The current compiler's Windows cross-host build passed, and its downloaded
installer passes archive, checksum and source-identity verification.** This is
an installer-package audit. No Windows executable was run or installed locally,
and no installed-file or relocation qualification is claimed.

## Source boundary

| Item | Exact identity |
| --- | --- |
| Compiler/runtime source on main | `c97d283d8df9c5500991f0750dde1b30de3207ed` |
| Compiler source tree | `f377559e9c9a8f1acad1cd4c984fc6a2bb50f68f` |
| PR #113 head | `55ef2c5f753db1713ffcad83e774e95ad441ab99` |
| Actual synthetic PR checkout in the package manifest | `403974c55c23b173d8b841c66f9feb2c19b7f76c` |
| Synthetic checkout and PR-head tree | `7cdb41576d8e5f09378a41414cf19604cb3de59e` |

The saved Git commit metadata gives the synthetic checkout's two parents as
the compiler revision and PR head above. Its tree equals the PR-head tree.
An independent local Git comparison checks every one of the 9,136 tracked
leaves, including modes and object identities: 9,132 are unchanged, and the
only differences are `PLAN.md`, `README.md`, `doc/README.md`, and
`doc/WASM-DELIVERY-2026-12-02.md`. Thus the compiler/runtime implementation and
packaging workflow are unchanged. This source comparison is not a claim that
two separately built installer binaries would be identical.

## Observed jobs

The public API responses were captured between **09:20:50 and 09:20:54 UTC
(10:20:50–10:20:54 CET)** on 2 December 2026. Individual request timestamps are
retained; these are observations of a changing service, not an atomic snapshot.

| Run and job | Observation |
| --- | --- |
| [Cross-host run 46843274823](https://github.com/CrispStrobe/ack/actions/runs/46843274823), Windows job `143329041395` | Completed successfully at `09:12:52Z`; all 11 reported steps succeeded, including build/regressions and package upload |
| Same run, macOS job `143329040824` | Queued, `runner_id=0`, zero executed steps; not a pass and not a recorded failure |
| Same run, Linux job `143329043565` | Deliberately skipped for this same-repository PR event; not counted as a pass |
| [Main package run 46841265535](https://github.com/CrispStrobe/ack/actions/runs/46841265535), source job `143335369138` | Completed successfully; all five reported steps succeeded |
| Same main run, Windows job `143342280129` | In progress; acquired runner `1000537119` and started at `09:20:44Z`; one of five reported steps had succeeded at capture |
| Same main run, Linux job `143342282365` | Deliberately skipped on branch pushes, which use the separate C/C++ CI Linux package |

The macOS and main-release Windows annotation endpoints returned empty arrays
at capture. Neither requested run had a recorded failing job. These observations
give no reason to classify the macOS queue as a compiler failure or to retry
an active job. They do not predict the eventual results. The separate main
Windows run remains a distinct gate, with its own source and final conclusion.

## Downloaded artifact

| Item | Bytes | SHA-256 |
| --- | ---: | --- |
| [Artifact 15587936345](https://github.com/CrispStrobe/ack/actions/runs/46843274823/artifacts/15587936345) | 3,297,332 | `47e9f0d12bd00b33397c4a7533af19602a812ff9783378b1128e739aad4aa0b0` |
| Installer | 3,367,453 | `c50206295025de84882b3e1fd0d7e0d4c7562a624838b35fcc8c1b9c93c6e7ad` |
| Manifest | 777 | `25a9a0d3c217e0177a95f89300fb33fcb375b73fe2652dc217b810cdb8174e88` |
| Nested checksum file | 278 | `0301fe06c5eb7e7ed608a8bd10109ebb1ba554ec89d67390cb4a1fda41802eba` |

The outer ZIP matches GitHub's published artifact digest and byte count. Its
three entries have exact expected names, regular-file types, safe paths and
valid CRCs. The nested checksums match the actual installer and manifest bytes.
The manifest's complete fields, source tree, commit timestamp, version, host,
artifact name, byte count and hash are checked against the pinned Git/API
identities and downloaded bytes. Exact manifest and checksum bytes are retained
as `package.manifest.json` and `package.sha256`, including their CRLF endings.

This ZIP contains an NSIS installer, a manifest and checksums. It contains no
extracted installation tree or per-installed-file inventory. The installer
payload was not unpacked or executed; its installed files and target behavior
are consequently not independently checked here. Windows CI step conclusions
are retained observations, not a local replay or independent rebuild.

## Retained metadata and reproduction

`metadata.tar.gz` preserves all 12 exact public API responses and a capture
record containing request URLs, response sizes, hashes and timestamps. Its
deterministic bundle has 13 files, 64,850 expanded bytes and 9,313 compressed
bytes, SHA-256
`4f75952a3ad084ec593e7e758f005606f35340412505428f56a837d26d8aa9d8`.
`metadata-inventory.json` records every file's byte count and SHA-256. The bundle
was reopened and compared against the captured original bytes.

The responses include the two workflow runs, their jobs and artifacts, both
unresolved jobs' annotations, the three relevant Git commits and PR #113.
The full installer download is referenced by its artifact identity rather than
duplicated in this evidence directory. Retrieve that artifact while available
and reproduce the audit with a checkout containing the pinned source objects:

```sh
python3 audit-windows-package.py \
  --artifact /path/to/ack-windows-403974c55.zip \
  --repository /path/to/ack \
  --output /tmp/ack-windows-audit-replay
```

The verifier uses the frozen metadata by default, checks the complete metadata
bundle and each capture binding, verifies the source comparison and package,
and writes `audit.json` plus the two exact package metadata files. It invokes
only read-only Git commands and never runs the downloaded installer.

For a separately dated status observation, `capture-metadata.py --output
/path/to/new-empty-directory` makes read-only public API calls. Such a later
capture must retain its own identity and must not overwrite this checkpoint.
The sibling `../native-audit/retain-bundle.py` creates the deterministic bundle.

No CI job, branch, PR, release or source file was modified during this audit.
