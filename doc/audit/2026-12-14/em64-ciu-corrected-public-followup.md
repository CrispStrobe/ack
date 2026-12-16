# CIU public artifact verification for PR #363

[Wasm run 49161755702](https://github.com/CrispStrobe/ack/actions/runs/49161755702)
and [job 151232050630](https://github.com/CrispStrobe/ack/actions/runs/49161755702/job/151232050630)
completed successfully. The [final workflow records](em64-ciu-corrected-public-final-workflow.json.gz)
confirm all twelve steps from the [original gate receipt](../2026-12-13/em64-ciu-corrected-public-gates.json).
They contain the final GitHub run, job and artifact fields available from the
connector. The artifact's workflow record supplies the head SHA. These later
records preserve the original gate receipt and leave its missing historical
API snapshot unreconstructed.

## Original package and images

The [original artifact audit](em64-ciu-corrected-public-artifact.json.gz)
checks artifact **16700133386** against its recorded length of **247,772,295
bytes** and SHA-256
`32be83a66fd722ab5db517d13bad45f8d713ee4cb5b683018e7ab5de1f0bfc17`.
The actual package checkout `fb7a5f94f86976a68714fc38e190a2bc10a9cb09`
and reviewed head `4160067e1ef91a4ac9ec4321be9442f726d28228` share tree
`77f1ebda503fad758524517b3ae6d1dc62be57f1`. The source inventory covers
10,946 files. The verifier checked all 165 package entries, Emscripten 4.0.23
and 691 input hashes for each browser.

All 693 hosted native fixtures match the local reference and both
[long32 and long64 profiles](../2026-12-13/em64-ciu-corrected-native-reports.tar.xz).
Twelve native-only function-result checks leave **681 public cases per engine**.

| Engine | Executed EM22/44 | Refused EM24 | Controls passed | Fatal cores with mask 0 | Fatal cores with mask 1024 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Node 22.16.0 | 448 | 233 | 5 | 216 | 18 |
| Chromium 151.0.7922.34 | 448 | 233 | 5 | 216 | 18 |
| Firefox 153.0 | 448 | 233 | 5 | 216 | 18 |
| WebKit 26.5 | 448 | 233 | 5 | 216 | 18 |

All **1,792 executions** and **932 explicit EM24 refusals** matched the
expected outcomes. The 18 masked cases per engine retain ignore mask 1024
and still report the illegal instruction. Each engine also rejects a wrong
mask in the negative control. The browser reports show the public worker,
a responsive main-thread timer, Playwright 1.62.0, zero page errors and zero
external requests.

## Reproduction and retention

The [original verifier](../2026-12-13/verify-em64-ciu-corrected-public.py)
ran unchanged with the [documented inputs](../2026-12-13/em64-ciu-public-reproduction.md),
including the local mask report. It validated 936 core bodies against the
corresponding image text, registers, masks and diagnostics. The
[retained bundle](em64-ciu-corrected-public-artifact-reports.json.gz)
contains 13 selected JSON reports. Each of the 1,872 embedded core
occurrences in host and raw reports was replaced by its length and SHA-256.
The [standalone omission ledger](em64-ciu-corrected-public-standalone-omissions.json.gz)
records lengths and hashes for 269 standalone core files elsewhere in the ZIP.
The [local ZIP was removed](em64-ciu-corrected-public-cleanup.json) after both
audits passed.

To reproduce the [offline result](em64-ciu-corrected-public-retained-verification.json)
from the checkout, run

```sh
python3 doc/audit/2026-12-14/verify-em64-ciu-retained.py
```

The offline check compares the retained reports with both native profiles
and verifies all execution and refusal outcomes and core omission records.
Rechecking the actual core bytes requires the original GitHub artifact.
This closes the public artifact follow-up for [#363](https://github.com/CrispStrobe/ack/pull/363).
Later compiler changes and SDK packages require their own qualification.
