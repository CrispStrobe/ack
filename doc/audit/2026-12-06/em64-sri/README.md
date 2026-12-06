# Full EM arithmetic right shift

[`9deb5e63`](https://github.com/CrispStrobe/ack/commit/9deb5e635e94fed04cc64309c1ee85fba2876cbe)
implements `SRI 8` on EM22, EM24 and EM44. The value occupies eight bytes
and the count occupies one signed guest word. Each shift replicates the sign
bit. For example, shifting −3 right by one gives −2, and shifting the signed
minimum right by 63 gives −1. The interpreter uses unsigned 64-bit operations
for the sign fill. For out-of-range counts it recovers at the nearest endpoint,
0 or 63. Checked images also produce warning 91 or 92 respectively.

## What ran

| Route | Result at the tested revision |
| --- | --- |
| Native tools on Linux x86-64 and static Linux i386 under QEMU user mode 10.0.13 | 146 checks per host. All 135 linked images were byte-identical across hosts, covering 48 EM22, 45 EM24 and 42 EM44 images. The predecessor interpreter at `366bc16c` refused all nine positive eight-byte vector images. |
| Installed native `ack` driver | All 45 inputs passed at both `-O0` and `-O1`. Traces confirmed the optimizer ran only at level one. The checked/unchecked controls passed their mode directly to the assembler via `-Rasld-+t` or `-Rasld--t`. |
| Compact optimizer comparison | With the assembler and interpreter held fixed, the predecessor optimizers missed 30 of 92 expectations on x86-64. The candidate passed all 92. |
| Extracted external-EM Wasm package | Node, Chromium, Firefox and WebKit each executed 90 EM22/EM44 images, refused the 45 EM24 images at the API boundary and passed four controls. The shift warnings in 45 diagnostic cases per host matched native execution. |
| Public compiler and runner in Node | Ten external-EM compile/link/run cases used the C startup and both optimization levels. Native and packaged compiler output matched byte for byte. The deliberately incorrect sign-bit expectation returned status 41. |

The Python oracle covers all 64 legal counts on distinct positive and negative
patterns, both extrema, immediate and stack-supplied widths, a stack sentinel,
and checked and unchecked invalid counts. It also exercises the narrower
signed shifts and malformed widths. The existing value and unsigned arithmetic
suites passed another 52 and 190 checks on x86-64.

The wide-vector fixture also exposed an independent optimizer defect.
Its input reader can flush a batch of 200 pseudo-instructions between a label
and its initializer. The optimizer assigned that label to the preceding
batch's data fragment and could then replace two different loads with one
load and a duplicate. The isolated regression uses two labels holding 7 and
4 and subtracts their values. Both old optimizers produced the wrong answer.
The fix preserves the label's unique fragment when its initializer has yet
to be seen.

A [local merge rehearsal with #181](integration-181.json) had one conflict,
in the adjacent signed and logical right-shift rules in `util/opt/patterns`.
Keeping each operation's guards passed both suites on Linux x86-64. All 135
signed-shift and 39 logical-shift images matched their individual branch
results byte for byte.

## Reproduce

Use a clean checkout of the tested revision and fresh output directories.
The [build guide](../../../WORKFLOWS.md) lists the native prerequisites.

```sh
make util/misc/+all util/opt/+all util/ass/+all +em-interpreter
python3 tests/wide-integers/em64-sri.py --staging .obj/staging --output .obj/sri
```

Add `--baseline-interpreter /path/to/predecessor/em_int` for the nine refusal
checks. For Wasm, build the external-EM profile with the pinned Emscripten
4.0.23 and replay the same images from its extracted archive.

```sh
python3 scripts/build-wasm.py --profile external-em
profile=.obj/wasm/profiles/external-em
python3 -m zipfile -e "$profile/ack-external-em-wasm.zip" "$profile/extracted"
python3 scripts/test-wasm-em64.py --package "$profile/extracted" \
  --native-report .obj/sri/qualification.json --browser chromium --output .obj/sri-chromium
```

Repeat with `--skip-node` and a separate output directory for Firefox and
WebKit. The [summary](qualification.json) identifies the archive, interpreter
and host versions. The [reports](reports.tar.xz) retain the 135 images,
plain EM sources, per-case results, driver and optimizer comparisons, hosted
compiler comparison script, and the first failing data-label receipt.
