# Eight-byte rotates in the full EM interpreter

At [`5be0d4c8`](https://github.com/CrispStrobe/ack/commit/5be0d4c82c01d00e4135784c535fe556ea96a72f),
`ROL 8` and `ROR 8` take an eight-byte value and a one-word rotation count.
Counts 0 through 63 rotate all 64 bits. Count zero preserves the bytes.
For larger unsigned counts the full interpreter uses 63, with warning 92 in
checked execution. The EM specification defines only the in-range results.

| Route | Result |
| --- | --- |
| Linux x86-64 and Linux i386 under QEMU | Each passed 222 checks. Each built and ran 204 images through plain EM, `em_opt` and `em_opt2`. The interpreter from `366bc16c` rejected all 18 eight-byte positive images. SHA-256 matched for all 204 images across host ABIs. |
| Installed Linux x86-64 `ack` driver | All 72 source fixtures compiled and executed at both `-O0` and `-O1`. Driver traces showed `encode → asld` at level zero and `encode → opt → asld` at level one. |
| Public full EM worker | Node, Chromium, Firefox and WebKit each executed 68 EM22 and 68 EM44 images, refused all 68 EM24 images, and passed four controls. The tested package contained the interpreter stage built with pinned Emscripten 4.0.23 and the production worker modules. The full SDK build has a separate CI replay. |

The test rotates Python bit strings and compares the result with raw
little-endian byte groups in the guest. It checks every legal count with both
immediate and stack-supplied widths, a sentinel below the operand and an
intentionally wrong high bit. Counts 64 and 65 exercise warning 92 and
recovery. Native tests also cover the narrower legal widths.

## Optimizer regressions

`loc 1; loc 1; ror w; tlt` must yield one because the rotated word has its
sign bit set. The old optimizer could fold the rotation to a positive host
integer and then fold the sign test to zero. Zero-distance rotates could
also erase an unsupported-width trap, and folding a stack-supplied width of
zero could produce an invalid immediate instruction. With the assembler and
interpreter held fixed, the predecessor optimizers missed the expected result
in 36 of 132 cases on x86-64 and 32 of 132 on i386. The candidate passed all
132 on each host.

The [native comparison](native.json) records tool identities, image digests and
per-case differences. The [driver results](driver.json) record every model and
optimization level. The [Wasm summary](wasm.json) identifies the module and
engine versions. The [full Wasm reports](wasm-reports.tar.xz) include stage
build commands, the four host reports and the 24-case Node warning check.

## Reproduce

Build from the repository root with the dependencies in
[the build guide](../../../WORKFLOWS.md). Supply a fresh evidence directory.

```sh
make util/misc/+all util/opt/+all util/ass/+all +em-interpreter
python3 tests/wide-integers/em64-rotate.py --staging .obj/staging \
  --output .obj/em64-rotate
```

Add `--baseline-interpreter /path/to/predecessor/em_int` to replay the 18
predecessor refusals. For the driver, use an installation with the three EM
platforms and their libraries. For example, replay the eight-byte right
rotation fixture and inspect the selected stages.

```sh
export ACKDIR="$PWD/.obj/staging"
for level in 0 1; do
  "$ACKDIR/bin/ack" -v -mem44 -O"$level" -o ".obj/rotate-O$level.out" \
    .obj/em64-rotate/em44-ror8-plain.e
  "$ACKDIR/lib/ack/em_int" ".obj/rotate-O$level.out"
done
```

To replay the retained images in the public API, use an extracted package
built from the same checkout as the native report.

```sh
python3 scripts/test-wasm-em64.py --package .obj/wasm/extracted \
  --native-report .obj/em64-rotate/qualification.json \
  --browser chromium --output .obj/em64-rotate-hosts/chromium
```

Repeat for Firefox and WebKit with separate output paths and `--skip-node`.
