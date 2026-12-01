# i386 set-membership bounds repair

## Scope and cause

The i386 NCG fast path for `inn 4` shifted a 32-bit set by `CL` without
checking the element number. x86 masks the shift count, so negative numbers
and values at or above 32 could incorrectly match a member. The separate
`.inn` library helper already rejects out-of-range values. The defect was
exposed while restoring the historical Algol 68 bootstrap comparator, whose
`[0,8]` test must accept exactly zero and eight.

Commit `986fd698d` checks the full element register with an unsigned comparison
against 32 before shifting. This also rejects negative values. Constant
out-of-range elements fold to false, while the fused constant branch rules
only construct masks for elements 0 through 30. Bit 31 uses the target shift
path, avoiding a signed `1 << 31` in the compiler when hosted on a 32-bit
machine. This repairs the shared i386 backend; Linux i386 CPU emulation is
the execution evidence recorded here.

## Regression and independent oracle

Run:

```sh
python3 scripts/test-i386-inn.py --staging <native-staging> \
    --output <evidence-directory>
```

The script generates EM and Pascal programs from Python sets. It checks empty,
singleton, sparse, top-bit and full sets. EM covers 45 indexes including every
bit 0 through 31, 32, 40, 63, 64, 127, 255, 256, negative indexes, and signed
32-bit extrema. It exercises variable indexes, a set spilled across a procedure
call, constant indexes returning values, both `zeq` and `zne` branch forms,
and the literal set `[0,8]`. Each positive EM executable checks 1,620 results.

Pascal checks 616 results per positive executable, using the documented
frontend integer-set size option through `--i31` so that membership reaches
`inn 4`. Its integer indexes omit the EM-only signed minimum, which ACK Pascal
warns is outside its symmetric standard integer range. The default Pascal
integer set occupies 16 bytes and uses the already-bounded helper; a default
set test alone would miss this fast-path defect. Both a variable set and the
literal `[0,8]` are tested.

At `-O0` and `-O1`, each language also runs an intentionally wrong expectation.
The EM negative control returns status 1 and reports exactly five failures;
the Pascal negative control reports exactly one failure. Expected output and
status are checked independently by the Python runner.

## Preserved comparison

| Compiler stage | EM positive, each optimization | Pascal positive, each optimization | Aggregate gate |
| --- | --- | --- | --- |
| Frozen baseline `86b67feb` | 92 incorrect results / 1,620 | 74 incorrect results / 616 | Failed as expected |
| Corrected NCG `986fd698d` | 0 / 1,620 | 0 / 616 | All eight positive/negative cells passed |

The [audit index](audit/2026-11-30/i386-inn/index.json) identifies compressed
before/after receipts, exact source and stage hashes, QEMU version, generated
fixture hashes, commands, executable hashes and observed output. The isolated
staging was copied from frozen `86b67feb`; only its i386 NCG executable was
replaced for the fixed run. The root WASM package and root staging were not
modified by this experiment. Hosted qualification and integration of the new
backend stage are separate gates.
