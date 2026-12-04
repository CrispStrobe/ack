# MINIX68K optimization selection and batch integration

The [combined candidate](https://github.com/CrispStrobe/ack/commit/52a30d27886396be39b7cadf12fde22974cfb444) preserves all of [#127](https://github.com/CrispStrobe/ack/pull/127) and the four-branch history in [#168](https://github.com/CrispStrobe/ack/pull/168). Its tree and GitHub's proposed merge tree are both `8a50c2a1eab2e30d44c096cbd0799a724c42c034`. The original pilot changed 82 paths. The combined candidate keeps 73 of them byte-for-byte, including every archived observation and the native runner. The [verification record](verification.json) identifies the nine paths reconciled with the new documentation, workflow or trace checks.

## What the historical guest runs established

The original C pilot used compiler `51c3e61b` and runner source `de76f10e`. Both `hello` invocations executed the same 3,776-byte binary in 1,681 guest instructions. Both `integers` invocations executed the same 16,711-byte binary in 5,833 instructions. The archived runs exited with the expected status and output. The old driver mapped the two flag spellings to level one. [Original independent audit](https://github.com/CrispStrobe/ack/blob/a6d738d9c168ab4c01394b64383b8ae623d3d7d7/doc/audit/2026-12-03/minix68k-pilot/portable-independent-audit.json)

## What changes with the corrected driver

| Compiler output | Historical `-O0` | Corrected `-O0` | `-O1` on both drivers |
| --- | --- | --- | --- |
| Readable EM for the MINIX target | `cpp cem opt decode` | `cpp cem decode` | `cpp cem opt decode` |
| Linked MINIX program | `cpp cem opt be as led cv` | `cpp cem opt be as led cv` | `cpp cem opt be as led cv` |

These stage sequences follow from the flag parser and target descriptors. The native Linux gate compiles, traces and executes the programs to obtain runtime observations. Every probe uses the same source, target and explicit flag as its linked guest cell. The [candidate harness](https://github.com/CrispStrobe/ack/blob/52a30d27886396be39b7cadf12fde22974cfb444/scripts/test-minix68k-pilot.py) retains the readable EM and both output streams. The [auditor](https://github.com/CrispStrobe/ack/blob/52a30d27886396be39b7cadf12fde22974cfb444/doc/audit/2026-12-03/minix68k-pilot/audit-pilot.py) checks the raw command, trace, artifact, source identity and guest evidence.

## Trace predicate checks

The two candidate Python trace predicates passed 36 scenarios using in-memory compiler output. Eight scenarios accepted the expected trace on either supported stream. Twenty-eight rejected a reversed optimization choice, altered stage summary, changed flag, second output stream, reordered stages, empty intermediate or failed compiler command. The checks exercised both fixtures and both levels. The host executed these functions with the Skulpt Python interpreter. To replay the cases with a local Python 3 installation, run the following from this evidence checkout.

```sh
python3 doc/audit/2026-12-04/minix68k-driver-selection/trace-controls.py
```

Native compiler and guest execution, archived-file digest verification, and source-inventory comparisons are covered by the [Linux qualification](https://github.com/CrispStrobe/ack/actions/runs/47366116562). The [desktop](https://github.com/CrispStrobe/ack/actions/runs/47366127752), [Wasm](https://github.com/CrispStrobe/ack/actions/runs/47366127827), [numerical](https://github.com/CrispStrobe/ack/actions/runs/47366127796) and [consumer](https://github.com/CrispStrobe/ack/actions/runs/47366127792) jobs refer to the same PR head. The open matrix covers 28 MINIX cells. This pilot exercises two C fixtures at two optimization levels.

## Actual Wasm compiler stages for MINIX68K

The retained corrected ACK driver, preprocessor, C frontend and local optimizer
ran on both canonical inputs using the MINIX68K descriptor and platform header.
The old driver ran against the same C stages and inputs. A private in-memory
host captured each driver's actual stage dispatch and the compact EM bytes at
its decoder call. Each compact output was independently requested from the
driver and compared by SHA-256. The [16 raw runs](wasm-driver-probe.json)
preserve the exact stage arguments, exit codes, traces and compact bytes.

| Input | Old `-O0` | Old `-O1` | Corrected `-O0` | Corrected `-O1` |
| --- | ---: | ---: | ---: | ---: |
| `hello` compact bytes at the decoder call | 84 | 84 | 98 | 84 |
| `integers` compact bytes at the decoder call | 361 | 361 | 462 | 361 |

The old driver invoked `opt` for both flags. The corrected driver omitted it
at level zero and invoked it at level one. All eight direct compact-output
compilations exited successfully. The eight readable-EM requests reached
the decoder observation point, which returned stage status 127 and caused
the driver to exit 1. Neither distribution ships `em_decode`. Readable-EM
completion, native linking and guest execution belong to the Linux pilot.

The general package supplied the three real compiler stages and common headers.
The reduced package supplied the corrected driver. These are retained binaries
from `9d09858a` and `e39af78e`. The run used the candidate's exact fixtures
and MINIX-specific source files. It exercised the packaged Wasm bytes through
the polywasm interpreter in a hosted JavaScript runtime. It does not expand the
public target set of either package.

The [replay script](wasm-stage-replay.mjs) checks all 16 stage sequences,
statuses, lengths and payload hashes. For a local Node replay, extract both
pinned archives into empty directories, then pass those two directories in order.

```sh
mkdir -p .obj/minix-trace/general .obj/minix-trace/reduced
git show 433d20ea797fa06ba87dd6450d385bfd99d848d6:doc/audit/2026-12-04/em-candidate-integration/ack-wasm-em22-em44-cpm.zip > .obj/minix-trace/general.zip
git show 9dd7c7166d8e039022fcda7c0965c6bf575dd21d:doc/audit/2026-12-04/combined-external-em/ack-external-em-wasm.zip > .obj/minix-trace/reduced.zip
unzip -q .obj/minix-trace/general.zip -d .obj/minix-trace/general
unzip -q .obj/minix-trace/reduced.zip -d .obj/minix-trace/reduced
node doc/audit/2026-12-04/minix68k-driver-selection/wasm-stage-replay.mjs .obj/minix-trace/general .obj/minix-trace/reduced
```

## Hosted Linux compiler and guest replay at `52a30d27`

The [Linux job](https://github.com/CrispStrobe/ack/actions/runs/47366116562/job/145156238593) built and executed the pilot on the batch head. Its [original Actions artifact](https://github.com/CrispStrobe/ack/actions/runs/47366116562/artifacts/15861885096) contains 25,662,834 bytes. The downloaded ZIP matched GitHub's SHA-256 `dc8ede4321f961766bd850e660445a062879bc1b3ae727ce0c83aa3f2362e125`. GitHub lists 4 March 2027 as the artifact expiry date.

The [independent audit](hosted-linux/independent-audit.json) reproduced the hosted audit file byte for byte. It checked 361 original files, a 9,861-entry inventory at the compiler and runner source revision, all 767 staged toolchain files, four optimizer probes, 33 guest observations and both process-cleanup controls. Its SHA-256 is `1c7dc39b58fc326f9b02f3c6d7c09b914f06e39606f895ce300a5fa09b98710d`.

A second Linux x86-64 host extracted the retained compiler to a fresh path and reran the four C cells and 29 controls with the hosted runner. The [replay](hosted-linux/native-replay.json) compares all 166 recorded files in the eight listed categories byte for byte, including the 33 guest result documents and their stdout and stderr streams. Four further verbose full links produced the same linked bytes as the original job.

| C fixture | Readable EM at `-O0` / `-O1` (bytes) | Linked bytes at each level | Executed instructions at each level | Guest stdout before the final LF |
| --- | ---: | ---: | ---: | --- |
| `hello` | 188 / 157 | 3,776 | 1,681 | `ACK wasm C/CPM` |
| `integers` | 1,159 / 925 | 16,711 | 5,833 | `CP/M sum=21 factorial=720 wrap=0` |

Both programs exited zero with empty stderr at each setting. The four readable-EM traces selected `cpp cem decode` at level zero and `cpp cem opt decode` at level one. The four full-link traces all selected `cpp cem opt be as led cv` for the MINIX68K descriptor, explaining the identical guest images within each fixture. These measurements cover native compilation and bounded application execution on the m68000 emulator.

### Reproduce the retained audit and fresh guest runs

Start in this evidence checkout on Linux x86-64. The read-only audit needs Python 3 and Git. The fresh replay uses the original hosted SDK and emulator. Download the ZIP while the artifact is available, with an account that can read workflow artifacts.

```sh
set -eu
receipt="$PWD/doc/audit/2026-12-04/minix68k-driver-selection/hosted-linux"
scratch=$(mktemp -d)
source_rev=52a30d27886396be39b7cadf12fde22974cfb444
git worktree add --detach "$scratch/source" "$source_rev"
cd "$scratch"
gh api repos/CrispStrobe/ack/actions/artifacts/15861885096/zip > artifact.zip
echo 'dc8ede4321f961766bd850e660445a062879bc1b3ae727ce0c83aa3f2362e125  artifact.zip' | sha256sum -c -
unzip -q artifact.zip -d hosted
python3 source/doc/audit/2026-12-03/minix68k-pilot/audit-pilot.py \
    --repo source --revision "$source_rev" --evidence-dir hosted --output audit.json
cmp audit.json hosted/independent-audit.json
cmp audit.json "$receipt/independent-audit.json"
mkdir sdk
tar xzf hosted/compiler-staging.tar.gz -C sdk
PYTHONDONTWRITEBYTECODE=1 python3 source/scripts/test-minix68k-pilot.py \
    --staging sdk --compiler-receipt hosted/compiler-build.json \
    --runner hosted/runner-build/plat/minix68k/emu/+emu/emu \
    --runner-build-receipt hosted/runner-build.json --output fresh
python3 "$receipt/compare-pilot.py" hosted fresh sdk > comparison.json
cmp comparison.json "$receipt/native-replay.json"
```
