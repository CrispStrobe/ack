# Reduced external-EM package on the combined driver and interpreter

This qualification package was built from
[`e39af78e`](https://github.com/CrispStrobe/ack/commit/e39af78ebfc9d8e47c88824fe036ff2afb4d8749),
tree `f38f910d6ec3e600daf17a5a885fb56983c2b495`. It combines the #165
driver and native mixed CLI, #166 budget-stop diagnostics, #167 reduced
distribution and the #156 i51 history on delivered main `1f76d460`.
The checkout had all 9,787 tracked paths and no local source changes.

| Artifact | Size or SHA-256 |
| --- | --- |
| [Qualification ZIP](ack-external-em-wasm.zip) | 1,412,301 bytes |
| ZIP SHA-256 | `77eb5226db9990bef9ec6c513916a6f3a290384880d0401d84797e9f968cfe9d` |
| Archived manifest SHA-256 | `dfda7e47e3a7575a41996d5cb907b087333fd8858287f27f8b422e8250af9c02` |

A clean build used the repository's pinned Emscripten 4.0.23 SDK and
`scripts/build-wasm.py --profile external-em`. The inventory check verified
55 archive entries, 39 virtual filesystem entries and 16 virtual stage paths.
All 34 extracted-package controls passed. They include checked EM22/44, CP/M,
Linux i386 under QEMU, pc86, native byte comparisons across all six targets,
mixed/standalone C refusal, and reuse after an error. MS-DOS was checked for
its executable format and against native output bytes in this package run.
The native mixed-link execution suite separately exercised DOSBox-X.

Six further public compiler/runner tests took readable EM to EM22 and EM44.
For each model, the default and explicit zero invoked the optimizer zero times,
matched the independent flagless native compilation and produced identical bytes.
Level one used the optimizer, matched native bare `-O`, and produced different
bytes on these fixtures. All six executions had the expected output, zero
stderr bytes and guest status 42. Substituting only the earlier Wasm driver
and its matching JS glue reproduced the regression in the first case.

`summary.json`, the compressed build receipt and the two result files identify
the measured source, tools, package and executions. The negative control records
its two substituted files and failing assertion. The [qualification workflow](https://github.com/CrispStrobe/ack/actions/runs/47354135610)
checks out the measured source explicitly and repeats the package and pure-EM
tests. The archive here is an integration checkpoint for review; the release
workflow and the four individual PRs have separate delivery status.
