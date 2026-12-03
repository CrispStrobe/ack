# Declared target data-model evidence

The later [HTTP-compatible checkpoint](http-compatible/README.md) records
implementation `e4f3a179` with 230 JavaScript/API controls and its own complete
46-cell compatibility pass. The evidence below retains the earlier
`48eeac098` checkpoint without relabeling its results.

Implementation source:
[`48eeac0986683df4783b70e5e1c511f2303227e9`](https://github.com/CrispStrobe/ack/commit/48eeac0986683df4783b70e5e1c511f2303227e9).
Its Git tree is `132b2c6e9ec51202af3ab94a8fb82be6803950ba`.
It preserves main through PR #135 at `a6f6d90ae` and does not include the
separate open MINIX68K #127, i51 #131 or W64 #134 implementations.

## Local regression controls

[`local-regressions.json`](local-regressions.json) records ten actual commands
run from the clean implementation checkout, with stdout, stderr and exit code.
All passed:

- 31 existing package-builder tests.
- 16 descriptor/parser tests, including independently specified facts for all
  23 platforms, C flag override controls and source drift.
- 16 package/documentation tests, including corruption with rewritten hashes,
  aliased and duplicate payload paths, stale-success cleanup and documentation
  drift without mutation.
- 51 declared-data-model API controls, 50 existing target API controls,
  22 request controls, 25 external-EM request controls and 20 offline controls.
- Generated-table check and `git diff --check`.

These test-method and control counts have different scopes; they are not
language/platform execution counts.

## Live compatibility with retained compiler payloads

[`compatibility-live.json.gz`](compatibility-live.json.gz) preserves 46
target/optimization cells: 23 platforms at `-O0` and `-O1`. Each contains the
complete positive and negative C sources, source hashes, actual stage results,
diagnostic bytes, and positive linked artifact bytes/hashes. Every positive
checks declared `sizeof` and member alignment and reaches the ACK linker.
Every negative adds an intentionally false integer-size assertion and must
fail in the actual C frontend with `array size is negative`; a generic host
failure cannot count as success. All 46 links and 46 intended refusals passed.
These are compilation/layout/link observations, **not target execution**.

The fixture uses the independently retained compiler package from source
`51c3e61b190763f50ec0fa6d0576d6bb7a2954ef`. Its original complete asset inventory
was rehashed before use. The fixture replaces only `runtime.mjs` and augments
`manifest.json` with the source-derived metadata; the other 144 package assets,
including compiler binaries and target filesystem payload, remain unchanged.
[`compatibility-provenance.json.gz`](compatibility-provenance.json.gz) records
the original source/manifest and asset identities, changed asset names and the
new runtime hash. The current live harness hash matches the implementation.

[`compatibility-descriptors.json`](compatibility-descriptors.json) checks the
actual decoded platform and frontend descriptors against current source:
24 exact byte/hash matches for the 23 platforms and shared frontend. Its
manifest hash matches the live report. These checks do not qualify source
changes after the retained compiler was built.

[`summary.json`](summary.json) binds all retained files with SHA-256 values.
Compressed JSON uses deterministic gzip metadata and can be inspected with
`python3 -m gzip -d` or any gzip-capable reader.

## Fresh source gates and delivery

The implementation checkpoint requested the following fresh GitHub runs:

| Workflow | Run |
| --- | --- |
| Wasm hosted compiler | [47099520586](https://github.com/CrispStrobe/ack/actions/runs/47099520586) |
| C/C++ CI | [47099520421](https://github.com/CrispStrobe/ack/actions/runs/47099520421) |
| cuf64 runtime | [47099520607](https://github.com/CrispStrobe/ack/actions/runs/47099520607) |
| Brickwright DOS and CP/M | [47099520418](https://github.com/CrispStrobe/ack/actions/runs/47099520418) |

All four were queued at this evidence checkpoint; no runner had started the
Wasm job. The updated Wasm workflow runs the new parser/API controls, verifies
actual descriptors after package extraction, executes the 46-cell live-layout
gate against that fresh package, and retains the existing full hosted matrix.
Do not treat the compatibility fixture as a substitute for these fresh gates.
PR #136 remains draft pending the applicable checks and source/artifact review.
