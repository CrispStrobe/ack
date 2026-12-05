# Full EM unsigned 64-bit logical shifts

[PR #181](https://github.com/CrispStrobe/ack/pull/181) adds `SLU 8` and
`SRU 8` to the full EM interpreter. The qualification compares implementation
`f6f6bed6f341c07e2ef188cfafbba54899c70c84` with its main-branch predecessor
`366bc16c4472c4d3ace4157cd4f17b7e3fbccb66`. The [receipt](qualification.json)
identifies the builds and the linked images used for the comparison. The
[archived JSON reports](reports.tar.xz) contain the per-case results and byte
oracles for the native and public-runner checks.

## Execution and optimizer behavior

Each instruction consumes one EM word for the shift count and eight bytes
for the operand. Counts 0–63 give an unsigned 64-bit result. Left shift
discards high bits and right shift fills from the left with zeroes. For
example, shifting `0x8000000000000001` right by 63 gives `1`. For counts
outside that range EM leaves the result undefined. The full interpreter
uses a count of 63 for recovery and emits warning 92 in checked images.

Older optimizers mishandled the compact EM44 sequence `ldc 1; loc 40; slu 8`.
The Linux x86-64 optimizer emitted `ldc 0`. The Linux i386 and Wasm32
optimizers emitted `ldc 256`. The mathematical value is 1,099,511,627,776. Both optimizer
variants now preserve the wide shift. The test decodes their compact output
directly because the full EM44 runner still refuses `ldc`. Execution fixtures
load eight-byte values from raw `U1` data and compare the result against
independently generated Python bytes.

## Regression coverage

- Each model exercises both directions, all 64 defined counts and five operand
  patterns with plain compact EM, `em_opt` and `em_opt2`. That gives 5,760
  result comparisons per native host. Guards below the operands check the
  number of bytes consumed from the stack.
- The previous interpreter rejected each of the 18 wide-shift images with
  `EODDZ`. The new interpreter executes those same images successfully.
  All nine narrow control images match the predecessor build byte for byte.
- The suite also checks out-of-range counts (64, 65 and an all-ones word),
  a deliberately wrong high bit, function-result invalidation, and refusal
  of 16-byte shift operands. The public Wasm runner supports EM22 and EM44.
  Its EM24 entries exercise the model refusal.

## Measured hosts

| Host and tool build | Observed result |
| --- | --- |
| GNU/Linux x86-64, GCC 14.2.0 | All 126 focused checks against the predecessor passed. The full unsigned suite passed 264 checks, the value suite passed 52 and the initializer parser passed 343 cases. |
| Linux i386 ELF32, GCC 14.2.0, executed under QEMU user mode 10.0.13 | Both revisions supplied six statically linked tools. All 126 focused checks, 264 unsigned checks, 52 value checks and 343 parser cases passed with a four-byte host `long`. All 18 wide-shift images matched the x86-64 build byte for byte. |
| Node 24.22.3 and Chromium 151.0.7922.34, reduced full-runner package built with Emscripten 4.0.23 | Each executed 65 EM22 and 65 EM44 images, refused all 65 EM24 images and passed four controls. Chromium opened 134 dedicated workers with zero external requests or page errors. |

This run qualifies the reduced interpreter package. Publication of an SDK
and verification of the complete compiler package have separate gates.

## Reproduction

Use clean checkouts of the two revisions above. In each checkout, build the
native tools with the repository's standard build dependencies.

```sh
make util/misc/+all util/opt/+all util/ass/+all +em-interpreter
```

Run the following from the implementation checkout with the predecessor
checkout at `../baseline`. Each output directory must be fresh.

```sh
python3 tests/wide-integers/em64-unsigned.py --shifts-only \
  --staging .obj/staging --baseline-staging ../baseline/.obj/staging \
  --baseline-source ../baseline --output .obj/shift-comparison
python3 tests/wide-integers/em64-unsigned.py \
  --staging .obj/staging --output .obj/unsigned64
```

For public-worker replay, set `ACK_WASM_PACKAGE` to the runner package
from the same clean revision. This command checks Node and Chromium against
the images in the native unsigned arithmetic report.

```sh
python3 scripts/test-wasm-em64.py --browser chromium \
  --package "$ACK_WASM_PACKAGE" --native-report .obj/unsigned64/qualification.json \
  --output .obj/shift-worker
```
