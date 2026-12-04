# Standalone full EM runners built from PR #169

These packages were built from the [reviewed source](https://github.com/CrispStrobe/ack/commit/175292eb74e96315c3a1f4ee286c06c382ccd584)
in a clean Linux x86-64 checkout. The build used the pinned Emscripten
4.0.23 toolchain and selected `em22 em44 cpm`. The two parent SDKs, the
interpreter binaries and the standalone packages were built in this run.
The sparse checkout omitted historical `doc/audit` and `doc/dist` data.
The [build summary](build-summary.json) gives exact tools, source identity,
commands, artifact digests and logs. The compressed build log and Wasm build
receipt retain the original compiler commands.

| Archive | Bytes | SHA-256 |
| --- | ---: | --- |
| Linux x86-64 tar.gz | 203,977 | `e03ccb481cf8bf9c36c78669b4dccae169ee4811bc4494c2fd3aad4909671514` |
| Portable Wasm ZIP | 115,699 | `478c45040b93ddfc4fc6263078b21448c4c258c3a797bb3afb44a391ea27e591` |

The [five-host gate](five-host.json) ran three identical linked images on native
Linux, Node 24.22.3, Chromium 151.0.7922.34, Firefox 153.0 and WebKit 26.5.
The arithmetic programs `em22.out` and `em44.out` printed their expected
output and returned 42. Run `host-io.out marker host.bin` to exercise
arguments, binary writes, seeks and reads, 32-bit integer limits and binary64.
The file was `41 00 42 0a` and the program returned 0 on every host.
The EM44 budget test stopped after one instruction at byte offset 3. Each
browser created six dedicated workers and made zero external requests.

The [eight Linux relocation cases](native-relocation.json) ran from a
space-containing path after removing the compiler installation. See the
[native packager controls](native-packaging.txt) and [Wasm packager
controls](wasm-packaging.txt) for repeatability and malformed-input coverage.
The standalone profile admits version-3 EM22 and EM44 images. The version-1
package/API/profile identifiers describe the supplied interface. Runtime
image-version checks and package inventory checks are distinct.

Verify the files with `sha256sum -c SHA256SUMS`. This is a qualification
snapshot of the PR head. The [runner guide](https://github.com/CrispStrobe/ack/blob/175292eb74e96315c3a1f4ee286c06c382ccd584/doc/FULL-EM-RUNNER.md)
shows how to invoke either package. The native and Wasm compiler interfaces
both received explicit `-O0`; this source predates the [driver
correction](https://github.com/CrispStrobe/ack/pull/168).
