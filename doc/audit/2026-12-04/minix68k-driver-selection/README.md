# MINIX68K optimization selection and batch integration

The [combined candidate](https://github.com/CrispStrobe/ack/commit/52a30d27886396be39b7cadf12fde22974cfb444) preserves all of [#127](https://github.com/CrispStrobe/ack/pull/127) and the four-branch history in [#168](https://github.com/CrispStrobe/ack/pull/168). Its tree and GitHub's proposed merge tree are both `8a50c2a1eab2e30d44c096cbd0799a724c42c034`. The original pilot changed 82 paths. The combined candidate keeps 73 of them byte-for-byte, including every archived observation and the native runner. The [verification record](verification.json) identifies the nine paths reconciled with the new documentation, workflow or trace checks.

## What the historical guest runs established

The original C pilot used compiler `51c3e61b` and runner source `de76f10e`. Both `hello` invocations executed the same 3,776-byte binary in 1,681 guest instructions. Both `integers` invocations executed the same 16,711-byte binary in 5,833 instructions. The archived runs exited with the expected status and output. The old driver mapped the two flag spellings to level one. [Original independent audit](https://github.com/CrispStrobe/ack/blob/a6d738d9c168ab4c01394b64383b8ae623d3d7d7/doc/audit/2026-12-03/minix68k-pilot/portable-independent-audit.json)

## What changes with the corrected driver

| Compiler output | Historical `-O0` | Corrected `-O0` | `-O1` on both drivers |
| --- | --- | --- | --- |
| Readable EM for the MINIX target | `cpp cem opt decode` | `cpp cem decode` | `cpp cem opt decode` |
| Linked MINIX program | `cpp cem opt be as led cv` | `cpp cem opt be as led cv` | `cpp cem opt be as led cv` |

These stage sequences follow from the flag parser and target descriptors. The native Linux gate compiles, traces and executes the programs to obtain runtime observations. Every probe uses the same source, target and explicit flag as its linked guest cell. The [candidate harness](https://github.com/CrispStrobe/ack/blob/52a30d27886396be39b7cadf12fde22974cfb444/scripts/test-minix68k-pilot.py) retains the readable EM and both output streams. The [auditor](https://github.com/CrispStrobe/ack/blob/52a30d27886396be39b7cadf12fde22974cfb444/doc/audit/2026-12-03/minix68k-pilot/audit-pilot.py) checks the raw command, trace, artifact, source identity and guest evidence.

## Trace predicate checks

The two candidate Python trace predicates passed 36 scenarios using in-memory compiler output. Eight scenarios accepted the expected trace on either supported stream. Twenty-eight rejected a reversed optimization choice, altered stage summary, changed flag, second output stream, reordered stages, empty intermediate or failed compiler command. The checks exercised both fixtures and both levels. The host executed these functions with the Skulpt Python interpreter. To replay the cases with a local Python 3 installation, run the following from this evidence checkout.

```sh
python3 doc/audit/2026-12-04/minix68k-driver-selection/trace-controls.py
```

Native compiler and guest execution, archived-file digest verification, and source-inventory comparisons are covered by the [Linux qualification](https://github.com/CrispStrobe/ack/actions/runs/47366116562). The [desktop](https://github.com/CrispStrobe/ack/actions/runs/47366127752), [Wasm](https://github.com/CrispStrobe/ack/actions/runs/47366127827), [numerical](https://github.com/CrispStrobe/ack/actions/runs/47366127796) and [consumer](https://github.com/CrispStrobe/ack/actions/runs/47366127792) jobs refer to the same PR head. The open matrix covers 28 MINIX cells. This pilot exercises two C fixtures at two optimization levels.
