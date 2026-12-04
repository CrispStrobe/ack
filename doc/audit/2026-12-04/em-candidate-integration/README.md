# External EM, full interpreter and browser editor integration

The clean three-target [Wasm package](ack-wasm-em22-em44-cpm.zip) was built from
[`9d09858a`](https://github.com/CrispStrobe/ack/commit/9d09858a141649a6916014aa50e6125f2d3f5170).
It compiles EM22, EM44 and CP/M applications. The compiler API links mutually
calling EM and C modules. In the editor, programs compiled for EM22 or EM44
run in the full interpreter. The public runner checks the
load-image version, unresolved references and header length before starting a
worker. The qualification below used this ZIP, its fresh native staging, and
Node 24.22.3, Chromium 151.0.7922.34, Firefox 153.0 and WebKit 26.5.

## Which changes were combined

| Pull request | Change in the tested tree |
| --- | --- |
| [#151](https://github.com/CrispStrobe/ack/pull/151) | Target data models and the existing full-EM exact64 increments, including the history from #134, #136 and #149. |
| [#155](https://github.com/CrispStrobe/ack/pull/155) | EM22/EM44 execution, cancellation, repeated runs and offline use in the browser editor. |
| [#160](https://github.com/CrispStrobe/ack/pull/160) | Mixed ANSI C and external EM input. Merged into main at `0845a659` during this verification. |
| [#162](https://github.com/CrispStrobe/ack/pull/162) | Version 3 admission for public EM22 and EM44 runner requests. |

The saved resolution in [the external-EM guide](../../../EXTERNAL-EM.md) covers
both C interoperation and machine-specific execution. It lists the implemented
8-byte operations and the remaining W64 work. #151 subsequently took in the #160
merge on main. Its refreshed head passed 51 external request and 134 data-model
checks and reproduced all 23 generated target declarations. A local Git merge
of the following three current trees resolved cleanly and reproduced every byte
of the original integration tree.

| Input | Commit | Git tree |
| --- | --- | --- |
| #151 after the #160 merge | `9d9254d9281d3679a79e5f8623f36d90e4dbbe4e` | `a670a139abd700fe09a864f1c17b81e03f2c8b21` |
| #155 | `8da55364870206e1cab22a4c9e8137f341f5dbc1` | `d970a9c8db38214048de583ab0d31b409885e1e4` |
| #162 | `5e4ca7e1c06c8e03c4b8f2169fa85e61e8f45e58` | `249c47dffbbb3fef435b66ccbf23322eff921711` |
| #151 + #155 | | `8a48f3a528d8270205b8ca652c581f49b0fc859f` |
| #151 + #155 + #162 | | `4cb72f063a269d439ae7b03d87766ebe924f8305` |

The [hosted candidate](https://github.com/CrispStrobe/ack/commit/ef17de17f623a7c28d19e9555d5def55e73a005e)
has the same final tree. The package manifest records the checkout used for the
local build. The integration branch has separate hosted [Wasm](https://github.com/CrispStrobe/ack/actions/runs/47299726791),
[exact64](https://github.com/CrispStrobe/ack/actions/runs/47299726853),
[Linux](https://github.com/CrispStrobe/ack/actions/runs/47299726750),
[numerical](https://github.com/CrispStrobe/ack/actions/runs/47299726828)
and [consumer](https://github.com/CrispStrobe/ack/actions/runs/47299726751) jobs.

## Observed results

| Check | Result |
| --- | --- |
| Host compiler matrix | Each of four hosts compiled 76 program/optimization cells. All 304 images matched native ACK byte for byte and executed with expected behavior under the native EM interpreter or CP/M emulator. |
| Actual browser editor | The three editors produced 57 native-identical downloads and executed 39 EM starters in-page. Each engine stopped a live program and reran its saved image, printing `restarted` and returning 7. |
| Cold offline editor | With the HTTP server stopped and the browser process restarted, all three engines compiled, downloaded and ran C for all three targets. All nine cases passed. |
| Mixed EM and C | Each host compiled, linked and ran calls in both directions at `-O0` and `-O1` for all three targets. The 24 outputs matched native ACK. EM22/44 returned 42 with the expected LF transcript. CP/M produced the expected CRLF transcript. |
| Header refusal and recovery | Twelve damaged linked images per host were refused before worker progress. Each group of refusals was followed by successful execution of the valid image on the same runner. |
| Exact64 on native tools | All 343 initializer-parser cases passed separately on native Linux x86-64 and static i386 under QEMU. The fresh 64-bit-host native tools passed 76 value/comparison checks and 223 unsigned-arithmetic checks. All 177 named fixture images matched the retained #151 native evidence byte for byte. |
| Public exact64 runner | Across Node and three browsers, 472 EM22/EM44 executions, 236 expected EM24 refusals and 32 control groups passed. Each browser case record, including returned diagnostic bytes, matched Node. |
| Declared storage models | Four packaged descriptors matched their source bytes. The C frontend linked six layout assertions and rejected all six intentionally incorrect layouts across the three targets at both optimization levels. |
| Source-level API and build tests | 31 Python build tests, 55 external EM request controls, 53 target API controls, 30 offline controls, 22 general request controls, and 134 data-model controls passed. Generated model declarations matched all 23 catalog targets. |

The [editor and matrix summary](browser-matrix-and-editor.json) separates native
execution of hosted compiler outputs from in-page browser execution. The
[raw matrix and editor archive](browser-matrix-and-editor.tar.xz) includes
the native comparisons, downloaded files, offline results and test commands.
The [mixed-language archive](mixed-c-em.tar.xz) contains the portable harness,
native reference runs and each host's observations. The `fresh/` records there
refer to this build. Earlier staged replays have distinct identities.

The [native and Node exact64 summary](exact64-native-node.json) binds the
source, original independent evidence and interpreter assets. The [raw
reports](exact64-native-node.tar.xz) retain the parser, native, public-runner
and descriptor observations. EM24 remains available to the qualified native
tests. The public Wasm runner refuses EM24.

The [browser exact64 summary](exact64-browsers.json) and [raw browser
observations](exact64-browsers.tar.xz) include the unsuccessful early
attempts. Firefox lost its content process in initial unsigned-arithmetic runs.
With adjusted cache, process and garbage-collection settings the complete
141-case unsigned suite passed on a single page with the same package, runner
and test inputs. The successful observations preserve the launch settings.

## Inspect the build

The ZIP is 1,987,978 bytes with SHA-256
`6a76ad50682dff9cef8907e277dc53b2b043bc7539ccd8f1d9cc4bd12527b79c`.
The manifest hash is `ff0e487ced890fd7969f380439be9344fb4c3abd8bf6d5176cd37c6b31456ff5`.
An independent inventory of all 9,780 Git entries reproduced the manifest's
source SHA-256, `1c10fab4981d83263e5e3fb5cdad8331dabd9500477a83116e422387cd136fca`.
The build records Emscripten 4.0.23. The
[build receipt](build-receipt.json.xz) records the compiler commands and
native staging. The [build log](build.log.xz) retains their output.

From this directory, run `python3 verify-package.py` with the tested Git
commit available. The verifier checks the ZIP, manifest, complete member set,
64 asset hashes, 13 UI/worker source files and 122 packaged filesystem files.
To rebuild, check out `9d09858a`, activate the pinned SDK and run
`python3 scripts/build-wasm.py --targets em22 em44 cpm --jobs 4`.

This qualification covers a three-target developer package. The full catalog,
native desktop installation and release publication have their own gates.
