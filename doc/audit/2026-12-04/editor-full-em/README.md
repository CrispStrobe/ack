# Three-target ACK editor qualification, 4 December 2026

The editor in [PR #155](https://github.com/CrispStrobe/ack/pull/155) runs linked EM22 and EM44 output from a fresh three-target ACK package. Chromium, Firefox and WebKit each compiled and ran every frontend example supported by the two EM targets. The same package also compiled and ran C for EM22, EM44 and CP/M after each browser restarted with its HTTP origin shut down.

## Build and package

The Linux build used commit `d51245e0b5de9d604a68bc3464dcb0032dd5a589`, Git tree `f8494603336c5e3f6d22b6f20dd48d5f9bc79da2`. Its source inventory contains 9,652 files and has SHA-256 `63b00b83348b7604f9d63706531093e36d764c219aa0252fc23ef18d9691f44a`. The repository's build script compiled the native ACK tools, built the Wasm stages and copied the editor assets from that checkout. The native staging inventory contains 173 files. The package exposes 17 compiler/tool stage declarations. The native staging and build receipts identify individual tools, inputs and compiler commands.

The repository pins Emscripten 4.0.23, release `aaa43392544d695232b70eda706d751f18980c2a`, compiler `7a5d93b50f6a3a35e85a0d2fc9e667b8498e6aed`. The Linux SDK archive used here has SHA-256 `5f1565fe45a1223cedf3b0300f5089c2c64954d2895b2aaedc85043c719be965`. [Official SDK archive](https://storage.googleapis.com/webassembly/emscripten-releases-builds/linux/aaa43392544d695232b70eda706d751f18980c2a/wasm-binaries.tar.xz)

The ZIP contains 65 files and is 1,982,793 bytes. Its SHA-256 is `d0a0f3b56712a8b7bd7f468f98d3922c32379c5050d135fe89e874f654011d54`. The manifest inside the ZIP and its retained copy have SHA-256 `2b0fa885a27f16457b452b710adac85bb5180ccb4907bde35a8ad1b5a2204fda`. This package is a local qualification artifact for the three named targets. [Package ZIP](ack-wasm-em22-em44-cpm.zip) · [Package manifest](manifest.json)

## Observed results

| Check | Inputs | Observed result |
| --- | --- | --- |
| Native and hosted compiler matrix | Six EM22 languages, seven EM44 languages and six CP/M languages. Two fixtures and both optimization settings per language. | 76 cells per host. Node, Chromium, Firefox and WebKit each emitted 76 images identical to native ACK. For each host, native `em_int` or the native CP/M emulator executed all 76 emitted images with the expected result. |
| Browser editor compilation and download | One starter for each of the 19 language/target pairs on each browser. | 57 downloaded files matched the corresponding native image byte for byte. |
| In-page full EM execution | C, Pascal, Modula-2, ACK BASIC, Fortran and Occam on EM22 and EM44, plus Algol 68 on EM44. | 39 browser runs produced the expected program output and exit status. Each engine also cancelled an EM44 execution and ran the retained image again with fresh input, observing exit code 7. |
| Cold offline execution | Fresh browser process with the installed profile after the HTTP listener was closed and a TCP connection probe was refused. | Each engine reloaded the saved editor, compiled C for all three targets, downloaded the native-identical images and executed them in-page. All nine runs produced the expected output, empty stderr and exit code 0. |

The browser versions were Chromium 151.0.7922.34, Firefox 153.0 and WebKit 26.5, controlled by Playwright 1.62.0. The CLI matrix used Node v24.22.3. The compiler matrix and editor tests cover the selected fixtures. Other target profiles, external EM input editing, whole-language conformance, desktop installers and release qualification have separate acceptance tests.

## Inspect or repeat

Extract the package ZIP into one directory, serve it over HTTP from localhost and open its `index.html`. To check the retained bytes and results from a checkout of this evidence branch, run these commands in this directory.

```sh
sha256sum -c SHA256SUMS
python3 verify.py
```

The build archive contains the full source and native staging inventories, the original build receipt, compiler commands, logs, SDK identity and cold-offline observations. The matrix archive includes all four original qualification directories and native and hosted images. The editor archive includes the original three editor reports and all 57 downloads. [Build and offline receipts](build-and-offline.tar.xz) · [Compiler matrix](compiler-matrix.tar.xz) · [Editor reports and downloads](editor-artifacts-and-receipts.tar.gz)

With the compiler dependencies installed and the pinned SDK active, run the repository's normal entry points from the exact source checkout. The commands below show the Node and Firefox gates. The corresponding `chromium` and `webkit` runs use their own output directories. Browser executables must be available to Playwright.

```sh
python3 scripts/build-wasm.py --targets em22 em44 cpm --jobs 6
python3 scripts/test-wasm-targets.py --targets em22 em44 cpm \
  --em-int .obj/wasm/native/staging/lib/ack/em_int
python3 scripts/test-wasm-targets.py --targets em22 em44 cpm \
  --em-int .obj/wasm/native/staging/lib/ack/em_int \
  --browser firefox --skip-node --output .obj/wasm/targets-firefox
python3 scripts/test-wasm-target-editor.py --targets cpm em22 em44 \
  --browser firefox --output .obj/wasm/editor-firefox --timeout 60
```
