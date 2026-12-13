# CIU hosted qualification handoff

The implementation is published as [PR #363](https://github.com/CrispStrobe/ack/pull/363).
Reviewed head: `4954b6e9e75c926e0171bda1f62464191952b622`.
Complete tree: `633ebf88ef589fd9399ad318b33b05b7d7647320`.
Base: `580c12f6fc27245fa4393e144a564e10ad2806f0`.
The PR's synthetic checkout `77fd86f522a38efe3603e5bf5107fdc97280f18f`
has exactly the reviewed tree and those two parents.

The [reviewed source inventory](em64-ciu-source-inventory.json.gz) has
10,946 files and canonical SHA256
`877d39997f76ad667dcf5bdad6358daffd2cbe336bbcc5deefcd9e15b9c3fb4d`.
Local verification is complete in [the retained receipt](em64-ciu-local.json).
Hosted jobs were queued at publication. The full push and actual installed
Linux SDK have since passed; native long32/long64 and public gates remain
pending at this checkpoint.

| Required gate | Exact run | Retained result |
| --- | --- | --- |
| Push-event C/C++ CI | [49155928194](https://github.com/CrispStrobe/ack/actions/runs/49155928194) | All 126 Linux steps passed |
| Native long32 and long64 | [49155949773](https://github.com/CrispStrobe/ack/actions/runs/49155949773) | Pending |
| Pinned public Node and three browsers | [49155949691](https://github.com/CrispStrobe/ack/actions/runs/49155949691) | Pending |

Keep the reviewed source fixed while collecting results. Documentation-only
receipt updates do not replace the implementation head or require another
product build. Before merging, require the full push run and both native
profiles to pass, and all twelve public exact64 steps to complete successfully:
rotations, values, unsigned arithmetic, CUU, CII, CUI, CIU, signed right shift,
signed multiplication, signed left shift, division and remainder.

Download original native artifacts; verify ZIP size/digest and actual checkout,
source inventory and tool identities. Run [the independent verifier](verify-em64-ciu.py)
on both CIU reports and compare all source, compact, linked-image and runtime
contract dictionaries. Each native ABI is expected to execute 768 checks over
693 candidate images, with 681 public contracts and 75 predecessor controls.
These are harness expectations until the actual hosted reports are audited.

The [actual Linux SDK audit](em64-ciu-installed-sdk.json) is complete. All three
original artifacts and 928 installed entries verify, along with source and
original relocation/runtime receipts. The fresh installed-only replay passes
693 CIU checks/images and 12 C frontend controls, matching the hosted fixtures
and tool binaries without a local ACK rebuild.

For public replay, keep native EM24 execution separate from the public EM24
refusal. The expected contract is 448 executed EM22/44 cases and 233 EM24
refusals per engine. Required step success and a complete artifact audit are
distinct evidence: if the broader Wasm job is still running, retain its state
and explicitly carry forward the original per-engine/package audit. Verify
source/package/image identities before recording an artifact-level pass.

Preserve original reports, but omit all native and embedded core/environment
payloads from published copies, with hashes and transformation receipts when
redaction is necessary. Do not publish temporary signed download URLs.
Merge with the expected reviewed head, verify the integration tree, then update
PLAN, HISTORY, the operation guide and shared roadmap with observed results.
The later CIF/CUF task and a new SDK release candidate remain separate.
