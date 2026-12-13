# Publishing the qualified ACK 0.1.0-rc.1 candidate

The selected source is `a10a60854d286d69be0cd4cef9a474de8de422db`, tree
`9834a041f4f6713aec88b85035db3b198db9319f`. It is an ancestor of `main`,
matches the #351 merge tree and defines `ACK_VERSION` as `0.1.0-rc.1`.
The fixed branch is `ci/release-rehearsal-rc1-a10a6085`.

## Completed prerequisites

- [Exact-source full push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49096412791): all 120 Linux steps passed.
- [Complete rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49099645387): all four native packages, Wasm, three target jobs and staging passed.
- [Complete downloaded audit](release-rehearsal-a10a6085-complete.json): all 19 payload checksums, four native package identities, both Wasm inventories, rendered notes, 48 original native relocation executions and all target receipts verified. No optional package is missing.
- [Remaining native audit](release-native-a10a6085-complete.json): Intel Mac archive and observations, Windows installer identity and separate native PE32 results verified. Original Linux/Apple Silicon inputs were rehashed against the current API records.
- [Linux SDK converter evidence](release-linux-sdk-a10a6085.json): the actual release package passes 57 `a65lod` and 139 `aslod` cases. Earlier source/package receipts remain separate.

The [generic verifier](verify-sdk-rehearsal.py) produced the complete audit:

```sh
python3 doc/audit/2026-12-13/verify-sdk-rehearsal.py \
  --repo /path/to/ack --work /path/to/downloaded-rehearsal \
  --revision a10a60854d286d69be0cd4cef9a474de8de422db \
  --basename release-rehearsal-a10a6085-complete
```

Its work directory contains the original `staged`, `linux-check`,
`arm64-check`, `x86_64-check` and `targets-{linux,macos,windows}` ZIPs,
their extracted contents and source-bound artifact metadata. The committed
JSON and compressed reports retain exact input hashes and observations.
The separate [native verifier](verify-release-native-a10a6085.py) checks
the additional native ZIPs against the API digests and original receipts.

## Next action: immutable tag

The authorized work session could write branches through the GitHub connector,
but its available actions did not include tag creation. A command-line push
preflight failed because Git had no authentication, and the browser was
signed out. No remote tag or release was created. This is an access blocker;
maintainer authorization was already given.

In a tag-capable authenticated checkout, first confirm the tag remains unused.
Then run:

```sh
git fetch origin main ci/release-rehearsal-rc1-a10a6085
git merge-base --is-ancestor a10a60854d286d69be0cd4cef9a474de8de422db origin/main
git tag -a v0.1.0-rc.1 a10a60854d286d69be0cd4cef9a474de8de422db \
  -m 'ACK 0.1.0-rc.1'
git push origin refs/tags/v0.1.0-rc.1
```

Do not force a tag update. Do not select current `main`: signed remainder
#352, ELF32 correction #353 and the subsequent AVR converter correction
are outside the frozen candidate. In particular, its old `aihexlod` can
abort on more than 65 symbols and can miss buffered output errors; see the
[post-candidate reproduction](aihexlod-preflight.json). Package qualification
does not erase these known product limitations. Any decision to include
later compiler changes needs a newly selected and qualified source; do not
move the existing frozen branch.

## Required publication verification

The existing tag workflow rebuilds the source under tag-based filenames; it
does not promote the rehearsal archives. Require source validation, Linux and
Windows packages, and the required target jobs to succeed. Its staging gate
rechecks the complete checksums and rendered notes before publishing a
prerelease. Optional assets that do not build must be named in the release body.

After publication, download the new assets, verify the exact `SHA256SUMS`
inventory, manifest revision/tree, embedded source records and version,
and run the Linux installed runtime checker and smoke program. Retain the
new native qualification receipts. Rehearsal digests do not qualify rebuilt
files. Update `PLAN.md`, `HISTORY.md` and `CHANGELOG.md` only after observing
the published tag, release and downloads.

Packages remain unsigned. Windows installer byte identity and the separate
13-program target suite do not establish a relocated installed-Windows-SDK
inventory. Mac executions took place on their original CI hosts. These limits
are preserved in the audit and release notes.
