# Fresh numerical and consumer evidence

The numerical PR job [144435546105](https://github.com/CrispStrobe/ack/actions/runs/47157527520)
passed at actual source `53493b99d0c7ebe9825f8f5f2930c0461c54d8b4`.
Its clean Git tree `beb057a9e7f3204e1446e94450f2329f678ad632` exactly matches
the push qualification candidate `2bb507e47fb596ac3484b3312cafc6d5ddc727f9`.
The later documentation head `ea129f11` is a separate source identity.

The original [numerical ZIP](numerical-pr-53493.zip) is retained unchanged.
The [compact independent review](numerical-pr-review-summary.json),
[complete review and member inventory](numerical-pr-review.json.gz) and
[auditor](review-numerical.py) verify 84 runtime cells, 306 retained source
instances, 84 executable hashes and 528 wide-integer streams. Both constant
suites pass 147 checks per target: 48 required frontend refusals, 97
acceptances and two linked executions. Their 596 captured streams, retained
artifacts and six wrong-oracle controls are checked too.

This inspects retained bytes and source definitions; it does not rerun ACK or
QEMU. Compiler/QEMU binaries are not present in the compact ZIP, so their
reported identities are checked for consistency rather than independently
rehashing those missing executables. Generated fixture text/expectations use
pure definitions from the pinned test source; this is not a second language
conformance run. Other numerical workflow stages have their workflow result,
not this W64-specific raw-content audit.

[Consumer source observations](source-checkouts.json) and
[compile outcomes](consumer-log-outcomes.json) distinguish the harness checkout
from the compiler. Fork-head builds candidate `2bb507e4` on push and synthetic
`53493b99` on PR. Both consumer-pin jobs compile the established baseline
`7afa32a0a0f13e865fa2e8104e442689005cd627`. Each has twenty expected compile
outcomes (eight DOS/CP-M language cells and twelve BASIC loop/optimization
cells); these are actual job-log observations, not target execution or a
new raw-consumer-artifact audit.

The frozen workflow snapshots record completed Linux/consumer/numerical results
and whatever remained pending at that observation. The final full-Wasm and
native-host outcomes are recorded separately after their own completion.
