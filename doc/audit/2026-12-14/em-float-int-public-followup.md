# Original CFI/CFU public artifact audit

[Wasm run 49227404325](https://github.com/CrispStrobe/ack/actions/runs/49227404325)
and [job 151442999438](https://github.com/CrispStrobe/ack/actions/runs/49227404325/job/151442999438)
completed successfully at 07:51:44 UTC on 14 December 2026. The
[final original API metadata](em-float-int-public-metadata.json.gz) preserves
the complete run, job, artifact and separately fetched PR objects.
All 15 required exact64 step objects match the unchanged, earlier
[pre-merge gate receipt](em-float-int-public-gates.json).

## Original archive and source identity

The unchanged [public verifier](verify-em-float-int-public.py) independently
audited original artifact **16728137328**, **267,074,277 bytes**, with SHA-256
`0ed7bf643e09dbbabc016df58714f559e8d2255c026a9762014282c88df1266d`.
The [full receipt](em-float-int-public.json) records the package, fixture,
numeric and engine checks. The [reproduction procedure](em-float-int-public-replay.md)
covers both the original archive and safe retained evidence.

| Identity | Exact value |
| --- | --- |
| Reviewed implementation | `5438a910a1ca77b0804aff93deb82351a95cc7e6` |
| Original synthetic checkout | `11b85a9e9ca101764b24e9c26758e5431453287d` |
| Implementation merge | `2efed95d50ac7bdf12ee15db42d5a4dc0bab9bd4` |
| Complete tree of all three | `0b593fd567e4838c912b55fb74fe3bb1d698533d` |
| Canonical source-inventory SHA-256 | `4aadb5bae52691a97d5da90e771ce40d42c32ef83e1cb7c83973fdc933fb9a03` |
| Original distributed package SHA-256 | `7f9a3706e35e84bb24be4152dcf53a19ff4f05df0dfe9347f8bdd354128337fa` |

The audit reconstructed all **11,085 source entries** from Git and checked
all **165 packaged payloads**, the nested package inventory, identical
distribution names, build receipt and source-bound JavaScript wrappers.
Each browser's **1,201 input hashes** bind the package, fixtures and harness.
Duplicate run `49227404698` and later SDK candidates are separate sources;
their metadata or artifact bytes are not substituted here.

All **1,191 current native fixtures and runtime contracts** agree with the
qualified long32 and long64 profiles and independent component reference.
The audit rechecked **4,361 fixture files**, including original sources,
unoptimized encoded inputs, optimized compacts and linked images. Its
independent IEEE/rational oracle checked **18,693 rows**, **133 profiles**
and **52 literal anchors**. The original pre-optimization encoded-input
digest also agrees with both profiles in the [native receipt](em-float-int-native.json).

## Recorded engine outcomes

| Engine | EM22/44 executions | EM24 refusals | Controls | Cores with mask 0 | Cores with mask 1024 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Node 22.16.0 | 777 | 414 | 5 | 318 | 30 |
| Chromium 151.0.7922.34 | 777 | 414 | 5 | 318 | 30 |
| Firefox 153.0 | 777 | 414 | 5 | 318 | 30 |
| WebKit 26.5 | 777 | 414 | 5 | 318 | 30 |

All **3,108 executions**, **1,656 explicit EM24 refusals** and **20 controls**
pass. The original core reader independently verified **1,392 returned
cores**, including image text, length, registers and exact ignore masks.
It checked **1,368 stack depths**, **72 function-result register states**,
**120 function-result warning contracts** and **192 floating-shadow warning
contracts**. Browser observations verify worker isolation, responsive
main-thread timers, Playwright 1.62.0, zero page errors and zero external requests.

This session audited the original package and recorded engine results.
Native EM24 execution and public EM24 refusal remain distinct contracts.
A later source revision needs its own execution and package evidence.

## Provenance and refusal controls

The final run object has `pull_requests: []`; that field is preserved exactly.
The existing verifier accepts a complete separately fetched #371 object
only for that empty association. It checks the reviewed head, source branch,
both repository IDs, merged state, both Git parent sets and merge tree.
No change to the original public, native or core verifier was required.

The [control replay](verify-em-float-int-public-controls.py) validates the
real metadata and safe ledger, compares every original required-step object
with the final job, and rejects **22 deliberate mutations**. Fifteen controls
cover missing or mismatched PR identity, repository, branch, parents, merge
state, artifact provenance, conflicting run association and a failed required
CFI/CFU step. Seven cover runtime status, EM24 refusal, ignore mask, stack,
FRA state, floating warning and an unexpected core-body field. Result controls
recompute the mutated ledger's outer digest to exercise semantic checks.
All mutations affect temporary copies. The [control receipt](em-float-int-public-controls.json)
retains their actual outcomes and binds the untouched original evidence.

## Retention and replay

The [safe ledger](em-float-int-public-ledger.json.gz) retains the original
metadata, **4,541 audited input-member hashes**, exact runtime contracts,
tool identities and checked per-engine numerical values. Core lengths and
hashes are retained; all core bodies and raw diagnostic bytes are omitted.
The omission inventory accounts for **1,392 distinct core results**,
**2,784 embedded occurrences** and **269 standalone dumps** from other suites.
The original ZIP was read directly without extracting its core bodies, then
removed only after the original audit and retained verification succeeded.

The [retained verification](em-float-int-public-retained.json) and controls
can be replayed from the ACK repository root:

```sh
python3 -B doc/audit/2026-12-14/verify-em-float-int-public.py \
  doc/audit/2026-12-14 --verify-retained
python3 -B doc/audit/2026-12-14/verify-em-float-int-public-controls.py
```

These commands verify the retained schemas, hashes, source/workflow binding,
checked result fields and refusal controls. Rechecking omitted original
package, diagnostic and core bytes requires downloading the original archive
and following the full procedure. The [retention manifest](em-float-int-public-manifest.json)
binds all retained evidence and replay files.

This closes the original public-artifact follow-up for
[#371](https://github.com/CrispStrobe/ack/pull/371). The earlier native,
installed-SDK and integration evidence keeps its original source identity.
Complete SDK candidates, versioned releases and consumer adoption retain
their own qualification and publication requirements.
