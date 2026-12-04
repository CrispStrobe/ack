# Standalone EM runner qualification from main at `734ac299`

These runner packages reuse the interpreter bytes from the Linux and Wasm SDKs
built by GitHub Actions for the same ACK revision. Packaging and the executions
below used the [standalone runner candidate](https://github.com/CrispStrobe/ack/commit/175292eb74e96315c3a1f4ee286c06c382ccd584).
The parent archives remain identified by their full SHA-256 digests in the receipts.

| Input | Build | Artifact |
| --- | --- | --- |
| Linux x86-64 SDK | [C/C++ run](https://github.com/CrispStrobe/ack/actions/runs/47365040298) | 15860073160 |
| General Wasm SDK | [Wasm run](https://github.com/CrispStrobe/ack/actions/runs/47364994957) | 15862118602, nested `wasm/ack-wasm.zip` |

The [five-host receipt](five-host.json) records three identical linked programs
executed on native Linux, Node, Chromium, Firefox and WebKit. `em22.out` and
`em44.out` print the external EM fixtures' expected arithmetic results and
return 42. Run `host-io.out marker host.bin` in a writable working directory.
It checks its arguments, writes and reads back the four bytes `41 00 42 0a`,
prints the integer and floating-point results, and exits with status 0.

All five hosts agreed on the EM44 instruction-budget boundary after one
instruction, at byte offset 3. The [native relocation
receipt](native-relocation.json) records eight runs with the extracted SDK
removed. Separate native and Wasm packaging checks exercised malformed inputs
and repeatability. The exact native and Wasm image bytes agreed when both
compiler interfaces requested `-O0`. This main revision interprets explicit
`-O0` as level one. The driver correction is in [PR
#168](https://github.com/CrispStrobe/ack/pull/168).

Verify the saved bytes with `sha256sum -c SHA256SUMS`. See the [standalone
runner guide](https://github.com/CrispStrobe/ack/blob/175292eb74e96315c3a1f4ee286c06c382ccd584/doc/FULL-EM-RUNNER.md)
for extraction, native execution and the portable worker API.
