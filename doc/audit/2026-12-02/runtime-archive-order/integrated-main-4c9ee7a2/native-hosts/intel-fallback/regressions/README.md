# Intel macOS retained regression audit — prepared

This directory prepares the independent retained-byte audit for the isolated
Intel macOS workflow at head
`6df1088d7a900462bd31a48e5c67f5a37b7d962b`, run `46979284131`.
The compiler checkout remains exact original main
`4c9ee7a2d19df66f12568a034bdc3f3c14e91806`, tree
`e27db8a8af3c55047fb039f924e5cc19737e8903`.

At this preparation checkpoint, the actual optimizer and EM-metadata
artifacts have not yet been downloaded or audited here. The counts below are
expectations derived from the pinned original scripts, not completed Intel
results.

| Original regression | Expected retained evidence |
| --- | --- |
| Optimizer binary output | Four filename/stdin cells across the two selected optimizers; eight ordinary/library outputs and decode/encode round trips; two deliberately corrupted streams rejected by the byte oracle |
| C logical source metadata | 90 candidate cells; 24 paired compact-byte comparisons, 12 debug comparisons preserving physical N_SO, and one recorded tool-stability check; no baseline compiler selected |
| Archive padding | 16 complete archive-byte comparisons plus extraction/print compatibility observations; 18 successful controls |
| Staged Algol C metadata | 42 extracted C members across EM24/EM44; 86 retained listing/extraction/decoding commands |

The verifier reads pinned Git inputs and the actual artifact ZIPs; it never
runs the compiler, a target program or any of the original test scripts. It
uses the existing full-artifact verifier's digest and source-inventory
primitives. It independently checks original fixture definitions, complete
cell/control membership, logical source expectations, compact output and
round-trip bytes, exact corruption controls, fixture-derived archive geometry
and all declared retained stream/artifact references.

The source/host receipt and complete CI outcome are audited separately by the
parent Intel fallback record. Passing these four retained groups alone would
not prove that every other original Mac check succeeded.

## Replay after the artifacts exist

Use the independently fetched complete artifact-list response, not a
handwritten identity derived from the downloaded bytes:

```sh
python3 -B verify-regressions.py \
  --repo /path/to/ack \
  --metadata /path/to/github-artifact-list.json \
  --optimizer-zip /path/to/optimizer-artifact.zip \
  --em-zip /path/to/em-metadata-artifact.zip \
  --output /path/to/retained-regression-audit
```

The expected artifact names retain the actual workflow head:
`ack-em-opt-binary-macos-6df1088d7a900462bd31a48e5c67f5a37b7d962b`
and
`ack-em-library-reproducibility-macos-6df1088d7a900462bd31a48e5c67f5a37b7d962b`.
The verifier requires their API identities to belong to the exact run,
workflow head and isolated branch. It retains every original file payload
from both verified artifacts in a compact tar.xz with a complete byte/hash
inventory, alongside the unmodified original qualification JSONs.

## Explicit scope limits

The optimizer's negative decoder/reencoder exits may be zero or nonzero;
the required result is rejection of the deliberately changed bytes. Padding
legacy inputs/read snapshots intentionally contain nonzero or missing final
padding. Those inputs must not be mistaken for failed rewritten outputs.

Padding extraction files disappear with the original temporary directory;
their contents remain a CI observation. The printed member can be checked
against retained stdout. Staged tool binaries and complete Algol archives are
recorded by digest but are not included in these artifacts. The Algol
checker's line counts are observations, not independently specified expected
values.

Despite the artifact container's name, this Mac job does not run complete
EM-library regeneration. No 2,460-member/34-archive regeneration, target
execution, whole-package reproducibility or arm64 qualification is claimed.
