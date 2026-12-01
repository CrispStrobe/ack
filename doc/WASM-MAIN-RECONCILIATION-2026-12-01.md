# WASM reconciliation with current main — 2026-12-01

This continuation reconciles the complete hosted-compiler candidate with the
already merged changes in PR #94. The implementation work in the separate
8051 session, including open PRs #95 and #96, remains separate. Current-source
CI and integration status are recorded in [PR #68](https://github.com/CrispStrobe/ack/pull/68);
the subsequent MIPS reproducibility continuation remains in
[PR #93](https://github.com/CrispStrobe/ack/pull/93).

## Source boundaries and preserved work

The reconciliation commit `5927b059061bba748e6b971ebeb60c586988ae56`, tree
`8653b2e0817e538296bc480eac1b06f634d8dd99`, has both original parents:

- Previous complete WASM candidate `dcd315fa89833e6e5ff27c50e789e87a4f137667`.
- Current main `462a80f53c55852299be1eb69b6cbf90f46db029`, including PR #94.

The remote tree was checked against the local resolved tree. The original
API/matrix/package recovery branches are ancestors of the WASM candidate.
PR #63's later, narrower exclusions and old backend output-capture mechanism
do not replace the canonical candidate's independently qualified profiles and
portable output buffer.

The merge keeps the incoming SFR transformations, library `-LIB` flags,
shortened division, Pascal basename option and link-time RAM checks. It also
keeps EM24/EM44 library handling, Occam target flags/runtime libraries,
target-derived Pascal file layouts, subnormal-comparison normalization,
portable backend output and the canonical browser compatibility adapter.
Native suite receipts and the stronger existing positive tests remain enabled.

## Correcting the combined RAM contract

The incoming small-board limit `0xc0` assumes a 16-byte interrupt reservation.
The complete WASM candidate retains the previously tested 32-byte reservation,
so combining the branches without adjusting the limit would accept images
that the actual startup rejects. The correct maximum DATA+BSS end is obtained
from the linked symbols `.stacktop - .minstack`:

| Target | Maximum DATA+BSS end |
| --- | ---: |
| STC12 | `0x320` / 800 |
| STC15 | `0x620` / 1,568 |
| STC89 | `0xb0` / 176 |
| STC15W | `0xb0` / 176 |
| MCS51 | `0x7f20` / 32,544 |

These are addresses, not the available payload sizes. For the two 256-byte
parts, `0x100 - 32 - 48 = 0xb0`; initialized data begins above address zero.
Equality at the boundary is permitted. An end above the boundary must fail
conversion and leave no output image.

`scripts/test-i51-memory-limits.py` links a minimal C program through the real
ACK driver, reads the actual startup symbols and checks the installed
descriptor against them. It then executes 45 cases: five targets, three
DATA/BSS distributions, and below/at/above the independently obtained bound.
Both the complete driver and direct converter are checked. Expected image
bytes are reconstructed from the documented ACK object section table, then
compared with decoded Intel HEX records; compiler acceptance alone is not a
pass. Each command is bounded and retains its generated source, logs, linked
image, output hashes and expected result.

Both native Linux and WASM workflows run the regression and retain its output
on failure. Existing CPU execution, interrupt-frame, Pascal output and complete
native/WASM byte-comparison gates remain independently required.

Fresh native suites also exposed a classification change in an existing capacity
exclusion: `core/newdispose` on STC89/STC15W now reaches Pascal's `NEW` allocator
and reports `EHEAP` instead of stopping at reset. It remains an explicitly
excluded allocation-success fixture. The harness recognizes only its exact
compact Pascal diagnostic `: error number 17\n` followed by status byte `0x12`,
with empty runner stderr and a successful runner process. The fixture must
already be declared under `--no-mem`; bare status bytes, unrelated languages,
other errors, additional output and undeclared failures remain failures.
`tests/i51/check-suite-classification.py` preserves those rejection controls.
The incoming promotions of `pascalsets` and `structcopy` passed on all five
targets with the retained 32-byte interrupt reservation.

## Regression controls and qualification scope

The [controlled prototype summary](audit/2026-12-01/main-reconciliation/prototype-summary.json)
and [raw receipts](audit/2026-12-01/main-reconciliation/prototype-evidence.tar.xz)
preserve the initial gate validation. This uses retained #68 staging plus a
freshly compiled converter and the reconciled descriptors. It is not a fresh
combined-source package qualification.

- Correct limits: 45/45 boundary cases and 5/5 descriptor contracts pass.
- Reintroducing only the two `0xc0` limits: six above-boundary driver cases
  incorrectly accept `0xb1`, while the independently limited converter rejects
  them. The gate exits with failure: 39/45 cases and 3/5 descriptors pass.
- Restoring the two limits returns to 45/45 and 5/5.

The prototype archive SHA-256 is
`af6230a85846de63cf51b1627fa9068c4a8a8e5b46aad7f21b47f5da160504d5`.
Its source and tool inventories preserve the exact controlled configuration.

Run the same gate against a freshly built candidate:

```sh
python3 scripts/test-i51-memory-limits.py \
  --staging .obj/wasm/native/staging \
  --output .obj/wasm/i51-memory-limits
```

The new Pascal basename behavior and i51 library changes intentionally affect
some generated binaries. Fresh hosted results must therefore be compared with
fresh native references. Earlier passing packages retain their original source
identities and do not qualify this combined revision. Final full CI, package
audits and guarded main/default delivery remain tracked by the PRs above.
These boundary checks establish link/conversion behavior; arbitrary program
stack needs and physical-board execution remain separate qualification.
