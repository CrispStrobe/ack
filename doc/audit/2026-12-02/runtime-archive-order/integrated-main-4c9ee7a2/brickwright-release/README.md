# Current-source release audit

Expected source: `4c9ee7a2d19df66f12568a034bdc3f3c14e91806`.
Existing manual release run:
[46961761423](https://github.com/CrispStrobe/ack/actions/runs/46961761423),
package job `143751476787`. It was queued at the initial audit observation;
no duplicate workflow was triggered. Its package job subsequently passed all
14 actual steps and uploaded artifact `15652061496`. The separate
`package-before-publication.json` records a successful byte/source audit while
publication job `143765988420` was queued. The strict complete-release verifier
remains unchanged; public release qualification is still open until successful
publication and exact tag/asset metadata are independently verified.

## Current artifact bytes

The downloaded artifact is **13,702,994 bytes**, SHA-256
`e1ffc583c2826fad643dabc5a48dd492026a1c5cf07498845f37031c97fdf18d`,
matching independently fetched Actions metadata. Its inner package ZIP is
**13,682,872 bytes**, SHA-256
`d38c9d6e9d2343f1a72b3b8725b26b3538d28ee7866f4c0d7593b01d6a9dbc11`.
The clean-source manifest identifies `4c9ee7a2`; its source inventory matches
9,148 Git leaves and complete tree `e27db8a8af3c55047fb039f924e5cc19737e8903`.
All 146 inner entries, 551 decoded filesystem payloads, and 218 canonical ACK
archives containing 17,306 members pass retained-byte checks.

`verify-before-publication.py` reuses the controlled wrapper/package primitives
and records only the completed package job and verified bytes. It makes no
public-release assertion. The extracted package can therefore support the
separate focused frontend replay without fabricating a publication result.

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
