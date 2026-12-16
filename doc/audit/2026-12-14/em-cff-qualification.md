# CFF floating-width conversion qualification

[PR #368](https://github.com/CrispStrobe/ack/pull/368), merged at `da9a666d`,
repairs full EM `CFF` on EM22, EM24 and EM44. The [operation guide](../../EM-FLOAT-CONVERSIONS.md)
defines its byte, width, stack and optimizer contracts. The
[integration record](em-cff-integration.json) binds the reviewed source,
synthetic test checkout and merged tree to the evidence below.

## What changed

Each width must independently be 4 or 8 before the operand is read. This
rejects aliases such as `3 -> 14` and preserves the first illegal-instruction
diagnostic through both compact optimizers. Legal identity conversions keep
every byte, including signalling NaNs. Actual width changes use integer
operations on the IEEE representation: exact widening, nearest-even
narrowing, gradual underflow, signed infinity on overflow and specified NaN
sign, payload and quieting behavior. Removing a widening round trip can
change a signalling NaN, so that optimizer fold is no longer applied.

The original [72-case probe](em64-cff-preflight.json) remains historical
evidence. The new regression checks both the repaired behavior and the old
interpreter/optimizer observations. It also checks floating-shadow warnings,
function-result invalidation, masks, stack depth and subsequent trap order.

## Source and gates

Reviewed head `58095793a2a3d509ef2c5ce62856271aee976450` and PR checkout
`228d70af2ee8cc24499c3f3de49a5ab047d9ecf2` have complete tree
`7ccc7d10409f4d266a79a97a4eada37df435f236`. The
[11,054-entry source inventory](em-cff-source-tree-inventory.json.gz) has
canonical SHA-256
`1c41fbb2bdbb0140686033fc0838e618dc885fdb7ac0428ff0fc67d30b709acb`.

| Check | Verified result |
| --- | --- |
| [Exact-head full push](https://github.com/CrispStrobe/ack/actions/runs/49211953805) | All 126 Linux steps passed |
| [Native long32 and long64](https://github.com/CrispStrobe/ack/actions/runs/49211987110) | 927 checks per host: 816 current cases and 111 predecessor observations |
| [Actual installed SDK](em-cff-installed-sdk.json) | Fresh execution of all 816 CFF cases; hosted and installed tools, fixtures, oracles and outcomes agree |
| [Required public gates](em-cff-public-gates.json) | All 14 exact64 steps passed, including CFF in Node, Chromium, Firefox and WebKit |
| [Original public artifact](em-cff-public-followup.md) | All 165 package entries, 2,176 EM22/44 executions, 1,088 EM24 refusals and 1,128 returned cores independently verified |
| [Sanitized local component](em-cff-local.json) | 927 checks passed; complete source tree matches the reviewed head |

The native byte-level corpus has 272 current cases per model, 7,332 exact
rational oracle rows and 22 literal anchors. The independent verifier checks
nearest-representable distances and ties separately from the implementation's
bit shifts. It also checks the original source, encoded input, optimized
compact and executable image hashes. The installed SDK agrees with both
native profiles on all 816 current fixtures and runtime contracts.

The installed-package audit verifies the original three artifact ZIPs,
all 928 installed entries and modes, the original 32-program relocation
checks with 16 output-checked executions, and the ELF requirements of all
104 SDK tools. Its highest required glibc symbol is `GLIBC_2.34`. The
[reproduction procedure](em-cff-installed-sdk-replay.md) distinguishes the
original artifact audit from later verification of retained reports.

## Retained evidence

The [native receipt](em-cff-native.json) and
[native verifier](verify-em-cff-native.py) cover the original long32/long64
artifacts; [replay instructions](em-cff-native-replay.md) distinguish original
ZIP verification from checking the retained bundle. The
[local preflight instructions](em-cff-local-replay.md) explain
the narrower sanitizer build, retained parser-generation inputs and
predecessor SDK tools. All reports preserve their original source identities;
the local compatibility run is explicitly identified as earlier evidence.

The [public gate receipt](em-cff-public-gates.json) records the required
steps at the time they passed. The broader Wasm job was still running at
integration. It subsequently completed successfully, and the
[original-artifact audit](em-cff-public-followup.md) now verifies its exact
package, worker and browser records. The [reproduction procedure](em-cff-public-replay.md)
distinguishes checking the original ZIP from replaying the retained safe ledger.
Native EM24 execution and public EM24 refusal remain distinct contracts.

## Remaining scope

This increment qualifies CFF on the tested native x86/x86-64 and public
wasm32 hosts. Other host architectures, mixed-endian and non-IEEE storage
need separate execution evidence. It does not admit new C integer types or
address widths. [CFI/CFU range and exception policy](../../EM64-FLOAT-CONVERSIONS-PLAN.md#cfi-and-cfu-range-and-exception-policy),
formatted I/O, exact serialization and the next complete SDK release retain
their own tasks. The frozen `31da8062` rehearsal packages predate this change.
