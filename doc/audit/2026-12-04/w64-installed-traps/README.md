# Guest-installed traps for eight-byte unsigned division and remainder

The [regression suite](https://github.com/CrispStrobe/ack/blob/3bfdcb825979e0b390c0534a4693f13738751239/tests/wide-integers/em64-unsigned.py) gives `DVU 8` and `RMU 8` a zero divisor. It installs a real EM procedure with `SIG`, checks the masked operation's eight-byte zero result, clears the mask, and inspects the trap number from inside the guest. On trap 6 (`EIDIVZ`), the guest increments a counter and returns with `RTT`. At the following instruction the sentinel beneath the original operands must be on top of the stack. A second `SIG` checks that the prior handler was reset, then rearms it and exercises a second return. The stack expectation follows the [reference interpreter](https://github.com/CrispStrobe/ack/blob/3bfdcb825979e0b390c0534a4693f13738751239/doc/em/em.i) and [trap specification](https://github.com/CrispStrobe/ack/blob/3bfdcb825979e0b390c0534a4693f13738751239/doc/em/traps.nr).

Each of the two instructions ran through the plain assembler path, `em_opt` and `em_opt2` on native EM22, EM24 and EM44. Twelve additional guest programs deliberately expect an incorrect trap number or stack sentinel. The former exit with status 42 and the latter with 41. The deliverable adds regression coverage for the existing interpreter behavior.

## Independently rebuilt native tools

Both builds passed 253 checks with the pre-arithmetic baseline enabled. The [Linux x86-64 build](native/lp64-unsigned.json) ran directly with a 64-bit host `long`. The [32-bit build](native/native-ilp32-predecessor.json) used statically linked i386 tools under QEMU user mode. A compiled ABI probe measured 32-bit `long` and pointers in that process. The oracle was run from the published test tree, and the receipts distinguish the runtime tool revisions. Both runs include 45 predecessor refusals and nine narrow baseline images. All 198 linked fixtures, including baseline builds, matched byte for byte across host ABIs. The [171-image index](native/runtime-images.sha256) identifies the cases exported to the public runner. Full [LP64](native/native-lp64-qualification.json.gz) and [ILP32](native/native-ilp32-predecessor-qualification.json.gz) reports preserve per-command and per-image evidence.

On [PR head `e4e6a8c6`](https://github.com/CrispStrobe/ack/commit/e4e6a8c645213a07b1d847d5e8faf6c81ddacd65), both native suites ran again with the same identified tools and predecessor. Each passed all 253 checks. The [final replay receipt](final-pr-head.json) records the clean checkout, original report digests and the GitHub test-merge parents. For each ABI, its 198 fixture records and 171 runtime expectations matched the earlier report exactly. The PR head and GitHub's test merge had the same tree.

## Replay on the packaged runner

The [four host results](portable/summary.json) cover all 171 unsigned-arithmetic fixtures. For each of Node, Chromium, Firefox and WebKit, 114 EM22/EM44 images executed, 57 EM24 requests produced the documented refusal, and four oracle and fresh-session controls passed. The new cases account for 12 successful handler executions and eight deliberate failure exits per host, plus ten EM24 refusals. The [independent Node comparison](portable/independent-handler-controls.json) rejected 12 incorrect expectations for those guests.

The [runner ZIP](https://github.com/CrispStrobe/ack/blob/85ff56357d4283d1d6e68e2af95bdc4266e1463e/doc/audit/2026-12-04/standalone-em-runner/combined-85c8e414/ack-em-runner-wasm.zip) was built at `85c8e414`. The [input identities](portable/input-identities.json) bind its archive, manifest, interpreter assets and case payload to their SHA-256 digests. The [original producer report](fixture-producer.json.gz) identifies the Linux SDK tools from the retained [175292eb package](https://github.com/CrispStrobe/ack/tree/85ff56357d4283d1d6e68e2af95bdc4266e1463e/doc/audit/2026-12-04/standalone-em-runner/candidate-175292eb/parents). The local fixture commit `555fd34a` and published fixture commit `3bfdcb82` have the same Git tree `901cb830adb7eb11dcd1106975744c583c798096`. A [second execution](canonical-fixture-producer.json.gz) on the published checkout matched all 171 image digests, expectations and tool digests. The package and the test driver retain their respective build identities.

With the evidence checkout as the working directory, set `runner_zip` to the downloaded runner above. The following runs the original payload through Node. The Python browser driver in `scripts/test-wasm-em64.py` uses the same JS harness and payload in real browser workers.

```sh
root=$PWD
evidence=$root/doc/audit/2026-12-04/w64-installed-traps/portable
(cd "$evidence" && sha256sum -c SHA256SUMS)
work=$(mktemp -d)
python3 -m zipfile -e "$runner_zip" "$work/runner"
gzip -dc "$evidence/runner-cases.json.gz" > "$work/cases.json"
node tests/wasm/em64-values.mjs "$work/runner" "$work/cases.json" "$work/node.json"
```

To rebuild inputs and qualify a fresh matching package in CI, the native exact64 and hosted Wasm workflows invoke `tests/wide-integers/em64-unsigned.py` and `scripts/test-wasm-em64.py`. The hosted workflow compares the producer checkout and its package before execution.

For a fresh four-host replay with Python 3.11+, Node and Playwright's Chromium, Firefox and WebKit installed, run the [replayer](replay-packaged.py) from this evidence checkout. It checks the runner ZIP, case payload and qualification harness hashes, then invokes the public runner and validates every host report.

```sh
python3 doc/audit/2026-12-04/w64-installed-traps/replay-packaged.py \
    --archive "$runner_zip" --output "$work/four-host-replay"
```
