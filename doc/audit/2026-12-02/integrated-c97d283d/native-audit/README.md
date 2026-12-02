# Current-source native package and i51 oracle qualification

**The Linux package at `c97d283d8df9c5500991f0750dde1b30de3207ed` passes its
independent package audit. The repaired oracle at
`5d8cb3340bcd1f14f646e859a7f7abaf8ba773a3` passes all 87 native/Node-hosted
assembly cases against separately built packages from that same compiler
source.** The twelve code-window cases pass all fifteen checks in both hosts.
Six deliberate corruptions of actual native output are accepted by the older
oracle and specifically rejected by the repair.

This is a scoped compiler-host/assembly result. It does not execute target
applications, repeat the full browser matrix, or establish new hardware,
mobile or browser support. The local hosted gate used **Node v24.22.3**.

## Source and artifacts

Compiler Git tree: `f377559e9c9a8f1acad1cd4c984fc6a2bb50f68f`.

| Input | Exact artifact |
| --- | --- |
| Native Linux package | [Artifact 15584448112](https://github.com/CrispStrobe/ack/actions/runs/46841265434/artifacts/15584448112), 16,061,292 bytes; SHA-256 `0d55f88c392996336e8f887e87286776fb8e38c492e6e5208b475d8891c7d3b9` |
| Native relocation observations | [Artifact 15583744174](https://github.com/CrispStrobe/ack/actions/runs/46841265434/artifacts/15583744174), 18,408 bytes; SHA-256 `bf93ee84254986abbabd642d914080e91fdc7f163a5b10eba19a4867bdd50bb4` |
| Separately built consumer WASM package | [Artifact 15586025654](https://github.com/CrispStrobe/ack/actions/runs/46842715018/artifacts/15586025654), 11,761,539 bytes; SHA-256 `4f9b0323306d11880e5359f2a7504c4f143ad287f33b033411ae59839f6f4412` |

The consumer workflow was dispatched externally. This audit downloaded and
checked its output; it did not dispatch the workflow or publish a release.
Its identity remains separate from the broad current-main WASM workflow.

## Package checks

`package-audit.json` records verification of the outer ZIP CRCs and exact
membership, nested checksums, source manifest and embedded provenance, and
every extracted native file's bytes and mode. The tar contains **769 regular
files and 136 directories**, without links or special files. Its recomputed
installation digest is
`025361d33e6b007eea5a70b7d23066f4cbc3df5a4439ee298c17ad66831fc70e`,
matching the installation recorded by the CI relocation gate. **252 packaged
files** are byte-identical to tracked Git blobs. All **23 target descriptors
and the frontend descriptor** match their explicit pinned source paths.
License and source notices are independently checked.

The relocation audit checks all **32 recorded link observations** and **16
recorded i386/m68k executions**, including their commands, source hashes and
literal output. These are existing CI executions, not additional local runs.
The original program binaries and QEMU executables are absent from this
receipt artifact, so their recorded hashes cannot be independently rehashed.
The original staging-hidden/restored condition remains a recorded observation.

`consumer-package-audit.json` verifies all **146 WASM package files**, **550
decoded payloads**, matching outer/inner manifests, and the build receipt's
package binding. An independent Git archive rebuilds the inventory of
**9,136 source files** and exactly matches source digest
`1fd15f99ef4e1253f97c4cf915eb2a7c17d5e90ad935cda2244b2bc9f3bc5905`.
Sixteen copied source assets are checked; the compatibility adapter's one
documented relative-import relocation is checked explicitly.

The native archive SHA-256 is
`2273819fc90f6534d4969d1919088b320582940b408a8bfb87450643ac31befe`.
The consumer's inner `ack-wasm.zip` SHA-256 is
`7f0d668ed47f6da893c97f8dec0430a95af53109c0f00876726e4f2972ea24a2`.
These are different distribution formats. Checking their provenance does not
constitute an independent compiler bootstrap or whole-build reproducibility proof.

## Actual output and regression controls

`native-output-audit.json` preserves four actual native driver invocations and
twelve backend invocations: `-O0`/`-O1`, default/no-peephole/legacy modes, and
user/library code-window flags. It retains commands, overrides, return codes,
stdout, stderr, EM inputs and generated assembly. All fifteen placement checks
pass for every original output; the installed native compiler remains unchanged.

Six mutations of the actual default/user/`-O0` output put a called thunk in
ROM, DATA, BSS, IDATA or IBSS, or add an unused BSS thunk. All six pass the old
oracle; all six fail the repaired `instructionsInText` check while the other
checks remain true. These mutations are checker controls, not evidence that
the compiler emitted invalid assembly. The earlier synthetic controls retain
their original six failures and subsequent passing log separately.

`hosted-command.json` and its logs record the full, unmodified repaired harness
invocation. Its **87/87 cases** include the **12 code-window cases**, **six
large-buffer cases** exceeding 32 KiB of assembly, and **three malformed-EM
cases** with expected diagnostics. All native/hosted assembly and stderr bytes
agree. The fixture inputs, actual outputs, hosted process reports and
qualification report are retained in the hosted bundle. The harness directly
checked native exit codes during the run; its retained per-case JSON does not
store a separate native process-return-code field.

`retained-replay.json` independently rehashes the bundles, binds retained
fixtures to pinned Git sources, and replays all 87 assembly/diagnostic
comparisons, the original twelve native placement cases, and six corruption
controls. This replay is not another compiler or target execution.

## Retained bundles

Each bundle has a readable `*-inventory.json` containing every file's size and
SHA-256. Creation fixes timestamps and ownership, and immediately compares
every archived file byte for byte with the original output.

| Bundle | Files | Bytes | SHA-256 |
| --- | ---: | ---: | --- |
| `native-output.tar.gz` | 62 | 5,174 | `e60da42940d02e89d2e8df1e15bea5c30aa916d02ca02cff0079147bbce3bde1` |
| `hosted-output.tar.gz` | 608 | 106,549 | `6309878ef2469877eb778e921c40695da230e8afe4e103c6c38f0ee7237dd294` |
| `relocation-receipts.tar.gz` | 51 | 4,065 | `2613cb89214d7853ccec0e6e11206dd275b1443fd58b007f877571d5c34057b0` |
| `consumer-metadata.tar.gz` | 3 | 69,375 | `2caab3c19945b52c28e31359c20d1773b276cccf9984919ef8f9ddb0d0bbaa42` |

The last bundle contains the exact consumer `manifest.json`,
`build-receipt.json` and `SHA256SUMS`. The complete native/WASM distributions
remain identified by their original artifact IDs and hashes; they are not
duplicated here.

## Reproduction

From this directory, an ACK repository containing the two pinned commits is
enough to recheck the retained byte comparisons without either distribution:

```sh
python3 replay-evidence.py --repository /path/to/ack
```

For fresh package extraction and native output, download the named artifacts,
use the filenames shown in `package-audit.json`, and use fresh output paths:

```sh
python3 audit-package.py --repository /path/to/ack \
  --downloads /path/to/downloads --scratch /tmp/ack-native-audit \
  --output /tmp/ack-native-audit/reports
python3 check-native-output.py --repository /path/to/ack \
  --oracle-checkout /path/to/checkout-at-5d8cb334 \
  --installation /tmp/ack-native-audit/extracted/ack \
  --scratch /tmp/ack-native-audit \
  --package-audit /tmp/ack-native-audit/reports \
  --output /tmp/ack-native-audit/reports
python3 audit-consumer-package.py --repository /path/to/ack \
  --artifact /path/to/downloads/ack-consumer-wasm-c97d283d.zip \
  --destination /tmp/ack-consumer-package \
  --output /tmp/ack-native-audit/reports
```

Then, from the checkout at `5d8cb334`, run the exact hosted gate:

```sh
python3 scripts/test-i51-output.py \
  --staging /tmp/ack-native-audit/extracted/ack \
  --package /tmp/ack-consumer-package \
  --output /tmp/ack-native-audit/hosted-output
```

`oracle-before.py`, `oracle-after.py` and `synthetic-controls.py` are exact
source snapshots for inspection; the complete harness should run from its
source checkout, where the fixture paths resolve.
