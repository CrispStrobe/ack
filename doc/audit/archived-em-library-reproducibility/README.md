# Archived EM-library reproducibility evidence

The [evidence release](https://github.com/CrispStrobe/ack/releases/tag/archive-em-library-evidence-20261201)
contains the Git bundle, its SHA-256 checksum, and commands for restoring the
original evidence branch. The bundle preserves the original files and commit
IDs. It uses `f67c4b5bb81ffc12b2740fce2c3aae5c34a52131` from ACK's public
`main` history as its prerequisite.

These small reports are exact copies from the archived revisions.

| Report | Original revision |
| --- | --- |
| [Integrated-source audit](integrated-source-audit.json) | `ee0048699bdac77fbf98f66ff52772b8598bed90` |
| [Guarded alignment receipt](guarded-alignment-receipt.json) | `ee0048699bdac77fbf98f66ff52772b8598bed90` |
| [Concurrent PR108 audit](concurrent-pr108-audit.json) | `3a2f28db737bd43643163db26406b5d9fd6345fc` |
| [Fresh combined package audit](fresh-package-audit.json) | `469c3eeb30ab1c5dc50b35cbaf8de9e46265d2b7` |

After restoring the bundle, recover the fresh combined package and its
companion files from the original audit revision.

```sh
git archive 469c3eeb30ab1c5dc50b35cbaf8de9e46265d2b7   doc/audit/2026-12-01/em-library-continuation-d4f465db | tar -xf -
```
