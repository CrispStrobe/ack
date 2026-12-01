# EM24 Fortran file creation — 1 December 2026

The full EM24 interpreter implements exclusive file creation, but the Fortran
runtime omitted `__em24` from its `F77_EXCLUSIVE_OPEN` platform selection. The
ordinary file fixture consequently stopped at its first `OPEN` with I/O status
22. Adding EM24 to that existing platform selection restores real exclusive
creation through the interpreter. It does not change the compact UART EMVM
file contract.

A controlled comparison replaces only `share/ack/em24/libfortran.a` in a copied
installed stage. The other 620 installed files remain byte-identical. At both
`-O0` and `-O1`, the retained runtime produces the exact `STOP 1` diagnostic;
the repaired runtime prints exactly `Fortran files passed\n`; and a deliberately
false data expectation produces the exact `STOP 2` diagnostic. The runtime's
historical zero exit status for STOP is insufficient by itself: the gate checks
those independent output and diagnostic bytes.

The six-cell [receipt](audit/2026-12-01/em24-fortran/controlled.json.gz) records
all commands, source and binary hashes, output bytes, changed archive hashes and
interpreter log hashes. Its [index](audit/2026-12-01/em24-fortran/index.json)
records compressed and uncompressed SHA-256 digests. This is component evidence
at source revision `62316bfe1d94d8b66335065f7fa6ff3f8b17460c` with the one-line
repair in the working tree; final combined package qualification is separate.

The maintained full runtime gate includes these ordinary file cases:

```sh
python3 scripts/test-fortran-runtime.py \
  --staging .obj/wasm/native/staging --target em24 \
  --output .obj/em24-fortran
```
