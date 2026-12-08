# Wide-model slice and specification gate (PLAN P2-3, M3)

Two things live here:

* `slice.c` — a C program that keeps exact 64-bit values and does pointer
  arithmetic, built for the **existing** EM44 path (`mes 2,4,4`: 4-byte
  words, 4-byte pointers). It is the proof that the current model can run
  64-bit *values* today, and that its pointers are not 64-bit.
* `spec-check.py` — the gate for the model *specification*
  (`doc/WIDE-EM-SPEC.md`): `RELO8`/`HF_WIDE` numbering, the pointer-sized
  mnemonic list against `h/em_table`, and `stdint.h`'s 2/4/8-byte pointer
  types.

The two gates above do not emit an 8-byte address. The isolated [W1 native
spike](w1/README.md) lowers a small ACK-generated 4/8 EM subset separately;
it is not an integrated backend or a wide libc build.

## Running

```
# the slice: builds with the staged ack, runs under em_int, compares stdout
# with a Python oracle and rejects a deliberately wrong oracle
python3 tests/wide-model/run.py --output .obj/wide-model/report.json

# the specification gate: no build needed, host cc for the header probes
python3 tests/wide-model/spec-check.py
```

`run.py` exits 77 when the staged `ack`/`em_int` are absent, so a CI step can
skip cheaply. `--staging` defaults to `.obj/nat/staging`.

## Why the slice avoids some 64-bit operations

Measured on this branch base (`efb40a6bd`, `NOTES-WIDE.md` M1-5), the EM44
runtime implements these 8-byte operations: constants (`ldc`), loads and
stores (`loi`/`sti`/`sdl`/`ldl` 8), add/sub/negate, and/cm, compare,
`slu`/`sru`/`sri`. It does **not** implement:

| Operation | Where it refuses | Symptom |
| --- | --- | --- |
| `MLI 8`, `DVI 8`, `RMI 8` | `util/int/do_intar.c` via `arg_wi` (`util/int/text.h:94`) | trap `Illegal odd or zero argument` |
| `SLI 8` (signed left shift) | `util/int/do_intar.c:122-130`, `arg_wi` | trap `Illegal odd or zero argument` |
| `CII` with an 8-byte operand | `util/int/do_conv.c:22-62` (cases 1/2/4 only) | trap `Illegal instruction` |
| `printf("%lld")` | em44 `libc`, no `ll` length modifier | prints `ld` |

So the slice never divides or multiplies a 64-bit value, never narrows one
with a cast, uses `unsigned long long` for shifts, and prints its 64-bit
hash byte by byte. Widening any of those gaps is W64-1 work, tracked
separately in `PLAN.md` P0-5.
