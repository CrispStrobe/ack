# Unsigned integer conversion in full EM

`CUU` consumes an unsigned value followed by two model-word operands giving
the source and destination sizes in bytes. Widening zero-fills the high bytes.
Narrowing keeps the low destination bytes, including when the source exceeds
2⁵³. An equal-width conversion preserves the bits. Each size is checked before
the interpreter accesses the value.

| Full interpreter model | Word / pointer bytes | Accepted source and destination widths |
| --- | --- | --- |
| EM22 | 2 / 2 | 2, 4, 8 |
| EM24 | 2 / 4 | 2, 4, 8 |
| EM44 | 4 / 4 | 4, 8 |

All combinations within each row are supported. Other widths take the
illegal-instruction trap. For example, on EM44 both `2 → 2` and `2 → 4 → 2`
trap. The `em_opt` and `em_opt2` peepholes check the sizes before removing
an identity or a widening round trip. Direct code generation for native
targets, signed conversions and conversions involving floating-point values
have their own qualification gates.

## Observed behavior

The [source and fixture checkpoint](https://github.com/CrispStrobe/ack/commit/4a8ea8cadaa45224e2fae67c1feced6a621a6250)
was tested against the [preceding main revision](https://github.com/CrispStrobe/ack/commit/366bc16c4472c4d3ace4157cd4f17b7e3fbccb66).
The test passes readable EM through the compact encoder and assembler. Each valid
fixture uses both immediate widths and widths loaded from memory, and checks a
word below the value to detect an incorrect stack effect. Expected output
bytes are calculated with Python integers, declared one byte at a time, and
compared by the EM program. Literal and computed results go through plain
assembly and both compact optimizers.

| Linux x86-64 execution | Observed result |
| --- | --- |
| 66 valid model/width/optimizer combinations | All returned zero after checking the bytes and stack guard. The fixture generator supplied 322 model/width/input vectors. |
| 96 invalid-input images | All raised the illegal-instruction trap, including width pairs that collided in the old decimal dispatch and literal conversions that the old optimizers could erase. |
| Six deliberately changed expectations | All exited with the fixture's mismatch status of 41. |
| Predecessor runtime on the same 66 valid images | All 39 images containing an eight-byte conversion trapped. All 27 narrow images returned zero. |
| Existing suites on the candidate | 52 value checks, 190 unsigned arithmetic checks and 343 initializer-parser cases passed. |

A separate static Linux i386 test under QEMU 10.0.13 checked the decoded
optimizer instructions and executed the resulting images. All 42 model/route
cases passed. These checks exercised valid identity and round-trip removal,
preservation of `8 → 4 → 8` truncation, and illegal-width traps. The
candidate i386 interpreter had SHA-256
`58d56d74e721de6bb117b22b5ade9c3206f6b1bb16446534af5d5eb726f7ca31`.

## Reproduce

Build the matching interpreter, assembler, compact encoder and both optimizers
from the checkout under test. The output directory for the test must be empty.

```sh
make util/misc/+all util/opt/+all util/ass/+all +em-interpreter
python3 tests/wide-integers/em64-cuu.py \
  --staging .obj/staging --output .obj/em64-cuu
```

To repeat the predecessor comparison, build the interpreter at `366bc16c` in
a second checkout and pass its executable as `--baseline-interpreter`.
The native report records source and tool identities, per-case image hashes,
the expected bytes and the observed exit and diagnostic for each invocation.

The public runner executes EM22 and EM44 and rejects EM24 at admission. To
exercise it against the same native images, use a Wasm package built from the
same clean revision and run the existing replay command. The Wasm workflow
runs this check on Node and the three configured browser engines.

```sh
python3 scripts/test-wasm-em64.py --package .obj/wasm/extracted \
  --native-report .obj/em64-cuu/qualification.json \
  --browser chromium --output .obj/em64-cuu-chromium
```
