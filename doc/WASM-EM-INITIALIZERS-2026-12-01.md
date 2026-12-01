# Retained compiled IEEE initializer regression

## Reconciliation

PR [#98](https://github.com/CrispStrobe/ack/pull/98) supplied a useful C fixture
for the full EM interpreter, but its loader patch was based on pre-#68 source.
Main `919090f403c49f2df89ef40c3eafe16fbccf7ced` already has the stronger loader:
it accepts signed canonical `inf` and `nan`, preserves the NaN sign, validates
the decimal grammar, and rounds a complete decimal with `strtod`. Replaying the
older parser would discard that work.

Published merge `c1c9dc174` preserves PR #98's `b0ce429a` ancestry and current main while
keeping main's `util/int/do_fpar.c` byte-for-byte. The original C fixture is also
unchanged (Git blob `7d0be80ba0ba99725a969554b41f7ecdce6d3b49`).
Published commit `c7f26fc31de1752c5999421cd3de6f2ec6391916` adds it at `-O0` and `-O1`
to `tests/wasm/em-int-host.mjs`. The existing Wasm workflow already runs this
gate for EM22, EM24 and EM44, so no workflow or compiler change is necessary.

The compiled fixture checks the loaded infinity/NaN bytes independently of EM
floating comparison and then checks a finite calculation. It complements the
existing directly injected initializer controls, which cover signed NaNs,
negative zero, decimal boundaries and malformed load strings. The fixture's
historical filename and success message retain the name EM22; all three full
EM models use the same binary64 layout examined by this fixture.

## Local qualification

The test source was clean at local revision `7710f8640`, tree
`2959da03bba6e8db682c7d412010c907a87ab474`. Published revision `c7f26fc31`
has that exact complete Git tree; its different commit identity records the
GitHub publication. Both source histories preserve the original fixture and
current main. The native toolchain and Wasm
interpreter came from the retained clean package at
`35bbd33c26fc5123370a0db77d47266d4d37d9b1`, built with Emscripten 4.0.23.
That package retains its original identity. Its full-interpreter source and
shared EM support inputs are unchanged from current main; the new branch
changes only the fixture, harness and this evidence.

| Model | Native/Wasm paired controls | Native executions | Wasm executions |
| --- | ---: | ---: | ---: |
| EM22 | 73 | 73 | 73 |
| EM24 | 73 | 73 | 73 |
| EM44 | 76 | 76 | 76 |
| Total | 222 | 222 | 222 |

All controls pass, including the six newly compiled fixture images executed
in both interpreters. Existing exact output, exit, diagnostics, log identity,
file, malformed-load and bounded execution checks remain intact. Each gate
hashes its compiler/runtime/fixture inputs before and after execution.

For an independent failure control, the retained pre-loader `do_fpar.c` from
`ce8e09ba702ae85148672a33f5cfcd11bcd6cf65` was compiled and linked with the
unchanged current native interpreter objects. All six fixture images fail
with `Float garbled in loadfile`; those same images pass under the canonical
interpreter. This isolates the earlier initializer implementation; it is not
a historical whole-toolchain rebuild. The current native and Wasm binaries
and shared staging were not modified.

The [machine-readable summary](audit/2026-12-01/em-ieee-initializers/summary.json)
records package, source, fixture and harness identities. The
[raw archive](audit/2026-12-01/em-ieee-initializers/qualification-evidence.tar.xz)
retains all three full gate reports, compiled images and run outputs, plus the
pre-loader source, reconstructed binary, commands and failure receipts.

## Reproduction

With a built canonical package and matching native staging:

```sh
for model in em22 em24 em44; do
  node tests/wasm/em-int-host.mjs \
    --package .obj/wasm/package \
    --native-int .obj/wasm/native/staging/lib/ack/em_int \
    --ackdir .obj/wasm/native/staging \
    --platform "$model" \
    --output ".obj/em-ieee-initializers/$model"
done
```

The new fixture is compiled by the native ACK driver, then executed by both
native and Wasm interpreters; separate hosted compilation of this fixture is
not claimed. Current PR CI and delivery are tracked on the PR. These results
do not establish general IEEE arithmetic, whole-language conformance or
physical-device/mobile/webview qualification.
