# Original CIF/CUF public artifact audit

[Wasm run 49177363062](https://github.com/CrispStrobe/ack/actions/runs/49177363062)
and [job 151281869419](https://github.com/CrispStrobe/ack/actions/runs/49177363062/job/151281869419)
completed successfully. The [original API records](em64-integer-float-public-final-workflow.json.gz)
preserve the final workflow, complete job and artifact metadata. All 13
required exact64 steps agree with the unchanged [pre-merge receipt](em64-integer-float-public-gates.json).

## Original bytes and source identity

The [full audit](em64-integer-float-public.json) verifies artifact
**16706538467**, **251,057,759 bytes**, with SHA-256
`d7e2ca35446eecacc49f81bfa3b3ef5ca987d5effc767aa94d8d2c050875f511`.
The [checked-in verifier](verify-em64-integer-float-public.py) ran unchanged
using the [original reproduction procedure](em64-integer-float-public-replay.md)
and the [native receipt](em64-integer-float-native.json).

Reviewed head `43dbe8b8d5b81f66382e52811fa1d7e5b69a3aab` and actual PR
checkout `f1a7d07435c1abfa18c730cc4af2aa39047f47c4` have the same complete
tree `8234011b8c78cc3270e6def467912de85f922091`. The verifier reconstructed
the 11,019-file source inventory from Git, checked the checkout's parent,
and verified all 165 package entries. Both distributed package names contain
the same bytes. Each browser's 946 input hashes match the package, fixture
images and checked-in harness.

All 936 native fixtures and their runtime contracts match the independent
local replay and both actual native host widths. The rational verifier
rechecks 3,365 IEEE expectations across 56 value sets; all 2,808 source,
compact and image files agree.

## Per-engine outcomes

| Engine | EM22/44 executions | EM24 refusals | Controls | Cores with mask 0 | Cores with mask 1024 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Node 22.16.0 | 624 | 312 | 5 | 402 | 24 |
| Chromium 151.0.7922.34 | 624 | 312 | 5 | 402 | 24 |
| Firefox 153.0 | 624 | 312 | 5 | 402 | 24 |
| WebKit 26.5 | 624 | 312 | 5 | 402 | 24 |

All **2,496 executions**, **1,248 explicit EM24 refusals** and **20
controls** pass. The original core reader independently validates all
**1,704 core results**, including image text and exact ignore masks. Checks
also cover **1,488 stack depths**, **48 function-result register states** and
**40 function-result warnings**. Browser observations verify the public
worker, a responsive main-thread timer, Playwright 1.62.0, zero page errors
and zero external requests.

These are checks of the original recorded executions and package, not a
fresh execution of each browser in this audit session. Native EM24 execution
and public EM24 refusal remain separate verified contracts.

## Retention and replay

The [safe ledger](em64-integer-float-public-ledger.json.gz) retains hashes
and lengths for 2,988 audited ZIP members, all runtime contracts, expected
register checks, per-engine output hashes and core lengths/hashes. Raw core
bodies and raw diagnostic bytes are omitted. The [omission inventory](em64-integer-float-public-omissions.json.gz)
binds all 1,704 distinct core results and their 3,408 embedded occurrences
to the original archive. It also records lengths and hashes for 269
standalone dumps from other suites; their bodies are omitted.

To repeat the [offline retained-data verification](em64-integer-float-public-retained.json), run:

```sh
python3 -B doc/audit/2026-12-14/verify-em64-integer-float-retained.py
```

This verifies the final API provenance, original gate identities, native
contracts, safe result fields, output hashes, register expectations and
omission inventories. It does not recheck original ZIP or core bytes.
Those require downloading the original artifact and following the unchanged
full reproduction procedure. The [retention manifest](em64-integer-float-public-manifest.json)
binds the safe files and documents removal of the local original ZIP.

This completes the public-artifact follow-up for
[#365](https://github.com/CrispStrobe/ack/pull/365). Later source revisions
and a complete SDK release require their own qualification.
