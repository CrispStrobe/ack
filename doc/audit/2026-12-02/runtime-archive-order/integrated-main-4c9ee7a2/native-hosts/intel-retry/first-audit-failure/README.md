# First retained-artifact audit failure

The Intel retry job passed all 14 actual steps, and the wrapper independently
verified its clean source/host receipt, MIPS artifact and all 17 exact command
traces. Its first retained-regression audit nevertheless failed with
`independent Git source digest`. The original [aggregate](retry-audit.json)
and [regression failure](regressions-audit.json) preserve that result.

Two independent comparisons of all 9,148 retained source entries identified
exactly eight differences: the actual Mac receipt records `0755` permissions
for the symlinks under `plat/linux68k/emu/musashi/example/`, whereas the Git
reconstruction uses `0777`. All 9,140 regular-file paths, modes, lengths and
SHA-256 values match the pinned Git tree. All eight symlink paths and targets
also match. The C and Algol retained inventories contain identical file arrays.

The raw host inventory digest is
`cdc24eee709aaef755a00266ed7e1f054de11539e055a249725c7a6466775777`.
Normalizing only those eight symlink permission fields produces the original
Git reconstruction digest
`1bc60c269ef3cad9f8eb7508af450d0ed7270e028ddb377a0da440235b6f180c`.

The retry verifier must preserve the raw inventory identity and independently
prove every entry against Git before adapting the host-metadata comparison.
The original source and prior audit helpers remain unchanged; the raw receipt
must not be relabelled with a different digest. Final audit results are recorded
separately after the complete regression checks pass.
