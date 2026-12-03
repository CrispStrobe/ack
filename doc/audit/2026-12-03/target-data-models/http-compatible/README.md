# HTTP-compatible declared data-model evidence

Implementation source:
[`e4f3a179b88f6f40caed8883bd6b91a4ebf3f4f5`](https://github.com/CrispStrobe/ack/commit/e4f3a179b88f6f40caed8883bd6b91a4ebf3f4f5).
Its Git tree is `c03223adf6e12e69b4036bbfde42edd835bfc78f`.
This checkpoint adds worker-safe SHA-256 verification when Web Crypto is
unavailable, preserving ordinary HTTP compilation. Web Crypto remains the
preferred path when available; the existing offline secure-context requirement
is unchanged. The earlier [48eeac098 evidence](../README.md) remains preserved
under its own source identity.

## Local regression controls

[`local-regressions.json`](local-regressions.json) records ten commands from
the clean implementation checkout, including stdout, stderr and exit code.
All passed: **63 Python test methods and 230 JavaScript/API controls**.
The Python suites comprise 31 existing package-builder, 16 descriptor/parser,
and 16 package/documentation methods. JavaScript controls comprise 113 declared
layout/integrity checks, 50 existing target checks, 22 request checks, 25 external
EM request checks and 20 offline checks. The generated-table drift check and
`git diff --check` also passed.

The 113 metadata controls include independent Node-crypto comparisons at SHA-256
padding boundaries and long inputs, with both a missing crypto global and a
crypto object without `subtle`. Correct payloads succeed and incorrect hashes
are refused. These are control counts, not platform execution counts.

## Actual compiler compatibility

[`compatibility-live.json.gz`](compatibility-live.json.gz) preserves 46
completed target/optimization cells: all 23 advertised platforms at `-O0` and
`-O1`. Each positive source checks declared C storage sizes and member alignment
and produces a nonempty linked artifact through the actual ACK linker. Each
negative adds a deliberately false integer-size assertion and must fail in the
actual C frontend with `array size is negative`. A generic host failure cannot
satisfy that control. All **46 links and 46 intended refusals passed**.

The report retains full positive/negative sources, hashes, stage results,
diagnostics and positive linked artifact bytes/hashes. Its harness hash is
bound to this implementation. These are compilation/layout/link observations;
they do not establish target execution, arithmetic semantics or hardware
support.

The retained compiler package comes from source
`51c3e61b190763f50ec0fa6d0576d6bb7a2954ef`. The fixture changes only
`runtime.mjs` and `manifest.json`; all other **144 assets**, including compiler
binaries and target filesystem payload, were rechecked unchanged.
[`compatibility-provenance.json.gz`](compatibility-provenance.json.gz) records
the original complete asset identities, original source, current wrapper
source and runtime hash. This is **not a fresh compiler build**.

[`compatibility-descriptors.json`](compatibility-descriptors.json) records
24 exact source-byte matches: 23 platform descriptors and the shared frontend
contract. Its manifest identity matches the compatibility package.
[`summary.json`](summary.json) binds all four retained data files with SHA-256
hashes. The compressed reports use deterministic gzip metadata.

## Pending fresh source qualification

These runs were requested for this exact implementation source:

| Workflow | Run |
| --- | --- |
| Wasm hosted compiler | [47100808522](https://github.com/CrispStrobe/ack/actions/runs/47100808522) |
| C/C++ CI | [47100808540](https://github.com/CrispStrobe/ack/actions/runs/47100808540) |
| cuf64 runtime | [47100808482](https://github.com/CrispStrobe/ack/actions/runs/47100808482) |
| Brickwright DOS and CP/M | [47100808537](https://github.com/CrispStrobe/ack/actions/runs/47100808537) |

At this evidence checkpoint the required jobs were queued without execution
steps; Windows and macOS were skipped by the existing policy. No fresh build
success is claimed. The Wasm workflow runs the new controls and this live
layout gate against a newly built package while retaining the existing hosted
matrix. This local compatibility evidence is not a substitute for those gates.
[PR #136](https://github.com/CrispStrobe/ack/pull/136) remains draft pending the
applicable checks and source/artifact review.
