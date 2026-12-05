# Released EM44 standalone Pascal package

The Brickwright checksum source from CrispLib SDK revision
`964aa570a409224e462f99c8a6d04af8251daaf9` compiles and runs in an offline
Chromium process with ACK release `734ac2999c30323dda7d699130ee4fa4abbd3ff5`.
The Linux x86-64 ACK compiler produced the same linked bytes on all four rows.
The native interpreter and the browser's full EM interpreter returned zero and
empty stderr on every row. See the [machine-readable receipt](released-standalone.json).

| Build with `-mem44 -O1`, source named `main.p` | Linked bytes | stdout |
| --- | ---: | --- |
| Empty Pascal main with the usual startup | 2,465 | empty |
| Same checksum application with two signature-matched no-op CRC procedures | 3,041 | `65535\n` |
| Exact editable example from the SDK | 3,597 | `10673\n` |
| Final digit changed from 9 to 8 | 3,597 | `14736\n` |

The CRC implementation adds **556 linked bytes** over the no-op provider with
the same application, edit string, procedure signatures and optimization.
The empty main measures the startup baseline. These numbers apply to this
source and compiler invocation.

| Distributed component | Bytes | What is counted |
| --- | ---: | --- |
| Full released compiler and runner ZIP | 13,653,589 | Downloaded archive including ZIP headers |
| Uncompressed package | 42,974,283 | All 151 ZIP members, including the manifest |
| Shared toolchain filesystem | 33,333,859 | JSON with 551 virtual files, already included above |
| Full EM interpreter | 256,552 | 77,445-byte generated JS loader and 179,107-byte Wasm binary, already included above |
| CrispLib standalone example SDK ZIP | 4,658 | Separate archive, including the source, line map and MIT notice |

The public compiler and runner load the Pascal frontend, optimizer, EM
assembler/linker and full interpreter. The receipt lists the package facade,
worker, JS/Wasm stages, browser installer and shell, target startup and
libraries with their byte counts and SHA-256 hashes. The verifier hashes each
physical asset and each decoded virtual file. It checks the eight distribution
notice files for ACK, Emscripten, compiler-rt, libc++abi, libunwind, musl,
the 8080 emulator and Fortran. The CrispLib SDK archive has its own fixed digest
and includes its MIT notice. Native ACK, its interpreter, Python/Playwright,
Chromium, and the release build's emsdk and 8051 test emulator run outside
the distributed Wasm package. This measurement covers file sizes. Runtime peak
memory and stack usage remain unmeasured.

The browser began with an empty package cache and installed the verified files
from a local HTTP origin. The test closed Chromium and the server, launched a
new Chromium process with the same profile, enabled offline mode, verified that
an uncached request failed, then compiled and ran every source through the
public workers. A separate empty profile refused installation when
`stage-em-int.wasm` was withheld. The receipt records the install error.

## Replay

Use the [source-addressed Wasm release](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-734ac2999c30323dda7d699130ee4fa4abbd3ff5)
and the [matching Linux x86-64 SDK artifact](https://github.com/CrispStrobe/ack/actions/runs/47364995067/artifacts/15860094022).
The SDK tarball SHA-256 is
`1f3e0901753d0369ea7d49a612a2481bbcf364022eb8ea7c944433eebb9cac1a`.
Rebuild the [CrispLib example](https://github.com/CrispStrobe/CrispLib/tree/964aa570a409224e462f99c8a6d04af8251daaf9)
from its pinned supplier checkout. The following commands run from this ACK
checkout, alongside extracted native tools in `native/ack`. Install Python
Playwright and its Chromium browser, or pass `--executable /path/to/chromium`.

```sh
revision=734ac2999c30323dda7d699130ee4fa4abbd3ff5
gh release download "brickwright-wasm-$revision" -R CrispStrobe/ack \
  --pattern ack-wasm.zip --pattern SHA256SUMS
git clone https://github.com/CrispStrobe/CrispLib.git crisplib
git -C crisplib checkout --detach 964aa570a409224e462f99c8a6d04af8251daaf9
python3 crisplib/tools/build-pascal-crc.py crc-em44.zip
python3 scripts/qualify-pascal-em44-package.py ack-wasm.zip native/ack crc-em44.zip em44.json \
  --sha256 "$(awk '$2 == "ack-wasm.zip" {print $1}' SHA256SUMS)" --revision "$revision"
```

The existing release-revision `tests/wasm/brickwright-package.mjs` gate also
passed all 16 checks with its pinned 8051 emulator. Its four CP/M language
runs, two MINIX68K checks and ten 8051 runs cover the rest of the release
smoke fixture. This EM44 receipt is for the standalone provider in the named
release. Requalify a release with the versioned C89 capability before using
the C89 provider in a consumer.
