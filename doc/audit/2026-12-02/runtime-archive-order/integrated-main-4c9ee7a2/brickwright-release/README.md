# Current-source release audit

Expected source: `4c9ee7a2d19df66f12568a034bdc3f3c14e91806`.
Existing manual release run:
[46961761423](https://github.com/CrispStrobe/ack/actions/runs/46961761423),
package job `143751476787`. It was queued at the initial audit observation;
no duplicate workflow was triggered. Current-source artifact and public-release
qualification remain open until that run produces verifiable bytes.

## Restored audit helper

`verify-release.py` implements the earlier preserved recovery procedure. It
requires independent artifact/run/job and public-release/tag metadata, checks
strict wrapper membership and checksums, validates nested package bytes through
the existing `compare-packages.load_package` implementation, reconstructs the
source inventory from Git, and checks canonical ACK archives through
`verify_artifact.archive_members`.

`checker-controls.json` records **11 passing controls** against the real audited
predecessor release (`d2da1324`), plus explicitly marked synthetic wrappers and
deliberate corruptions. The valid real artifact and explicit synthetic fixture
pass. Synthetic data is rejected in real mode, as are wrong sources,
missing/extra/duplicate checksums, inner WASM corruption despite repaired
wrapper hashes and receipts, wrong public asset digests, wrong tag targets,
and skipped workflow steps presented as successes. These controls validate the
checker; they do not qualify a `4c9ee7a2` package or create another build.

The completed predecessor artifact audit and independent broad/release package
comparison are retained separately in
`../../integrated-main-d2da1324/brickwright-release/COMPLETED-AUDIT.md`.

No public asset is downloaded a second time by this helper. Public API sizes
and SHA-256 digests are compared with the independently downloaded workflow
artifact files. No physical-hardware, mobile/webview, cross-host or ZIP identity
claim is made.
