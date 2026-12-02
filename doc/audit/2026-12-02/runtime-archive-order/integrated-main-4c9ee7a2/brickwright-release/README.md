# Completed current-source release audit

Verified source: `4c9ee7a2d19df66f12568a034bdc3f3c14e91806`.
Successful manual release run:
[46961761423](https://github.com/CrispStrobe/ack/actions/runs/46961761423),
package job `143751476787`. It was queued at the initial audit observation;
no duplicate workflow was triggered. Its package job subsequently passed all
14 actual steps and uploaded artifact `15652061496`. The separate
`package-before-publication.json` records the successful earlier byte/source
audit while publication job `143765988420` was queued. Publication subsequently
passed all four actual steps. The unchanged strict complete-release verifier
now passes against the final workflow, both jobs, exact tag, public assets,
and independently downloaded artifact bytes. `release-audit.json` records that
completed result. The initial queued and package-only snapshots retain their
original boundaries as historical observations.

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

`verify-before-publication.py` reused the controlled wrapper/package primitives
to make the verified package available for the separate focused frontend
replay while publication was waiting. That earlier result made no public
release assertion; publication was checked separately when it completed.

## Public release identity

[Release 466878016](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-4c9ee7a2d19df66f12568a034bdc3f3c14e91806)
was published at **20:53:15 UTC on 2 December 2026**. It is a non-draft
prerelease with the expected full source revision. Its lightweight Git tag
resolves directly to `4c9ee7a2`. All four uploaded assets have the expected
canonical download URLs, unique names/IDs, and public API size/SHA-256 identities
matching the independently hashed workflow artifact files.

`release-audit.json`, the raw artifact/workflow/job/release/tag API responses,
and `archive-members.json.gz` retain the result. The compressed inventory
records every archive/member hash and raw fourteen-byte member name;
`archive-members-retention.json` binds compressed and uncompressed bytes through
recorded digests and a verified lossless round trip.

Comparison with the separately audited broad current-source WASM package is a
subsequent integration check; this release audit does not assert its result.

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
