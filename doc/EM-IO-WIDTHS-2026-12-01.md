# EM read/write ABI widths

The shared EM `read` and `write` wrappers now pass and return the C ABI's
pointer-sized `size_t` and `ssize_t`. This fixes the word-2/pointer-4 model.
The previous wrappers loaded only a two-byte count and returned a two-byte
result there. C callers requested four bytes, which the full interpreter
reported as `Returned function result too small`; the stale upper bytes also
caused conversion failures in the genuine 2/4 Pascal/CPEM bootstrap.

Successful monitor results still undergo the unsigned-to-signed range check.
An error stores the monitor's word-sized error number in `errno` and returns
a pointer-sized signed `-1`. The equal-word/pointer paths retain their original
instructions; the independently compiled optimized EM22 and EM44 objects are
byte-identical before and after this change.

## Qualification

Clean source `0a5c5a01f86787539ff1498e45aedc8fe69d41a4` passes all 12 execution
cells: EM22, EM24 and EM44, each at `-O0` and `-O1`, with the original and an
intentionally altered expected byte. Each positive case checks every byte of
a read and write, the complete return counts, end-of-file, a zero-length write,
and invalid-descriptor `-1`/`EBADF` results. Transfers are 4,096 bytes on EM22
and 70,000 bytes on EM24/EM44. The latter cross the 16-bit count boundary.
The altered oracle must reach its specific rejection message and exit 1;
an unrelated runtime or ABI failure exits 2 and cannot satisfy that control.

The before-repair EM24 archive fails all four controls, with the expected
short-result diagnostic. Those failures are preserved alongside the passing
receipt, commands and object comparison in
[`audit/2026-12-01/em-io-widths`](audit/2026-12-01/em-io-widths/).
Each execution receipt records source, frontend, optimizer, assembler,
interpreter and runtime hashes, commands, exact outputs, file hashes and
interpreter messages.

The private EM24 libraries were rebuilt by `scripts/probe-a68-em24.py` from
this lane's source. The EM22 libraries were retained from the earlier combined
native stage at `65415d8b3`; the EM44 libraries and native tools came from the
retained modern A68 staging used for the independent 2/4 probe. Only the two
tested wrappers were replaced for the compatibility runs. This is a focused
ABI qualification with explicitly hashed reused stages, not a fresh full
distribution build.

Run the gate against a staging that provides the requested target libraries:

```sh
python3 scripts/test-em-io-widths.py \
  --staging /path/to/staging --runner /path/to/em_int \
  --target em22 --target em24 --target em44 --output .obj/em-io-widths
```

The default targets are the normally installed EM22 and EM44 models. EM24
remains a private restoration probe at this checkpoint. The genuine 2/4 CPEM
now reads its complete source, but its next failure is separately identified
as a Pascal nonlocal-GOTO saved-stack-pointer width defect; no Algol 68 2/4
frontend or application execution claim follows from this I/O repair.
