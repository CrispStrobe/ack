# Hosted Wasm artifact and independent five-host replay

GitHub's [Wasm qualification job](https://github.com/CrispStrobe/ack/actions/runs/47392767159/job/145250258943) passed for [PR #169](https://github.com/CrispStrobe/ack/pull/169). The [original five-host receipt](five-host.json) records the job's Linux and portable runner packages executing the same linked images. The [independent replay](replay-five-host.json) used the packages downloaded from GitHub.

| Provenance | Identity |
| --- | --- |
| GitHub Actions artifact | [15875944997](https://github.com/CrispStrobe/ack/actions/runs/47392767159/artifacts/15875944997), 213,034,360 bytes, SHA-256 `7ffacce7960533f15c9139fe78fa1d2c649ff6d563ed2ec42a37243f189b7c90` |
| Pull request head | `175292eb74e96315c3a1f4ee286c06c382ccd584` |
| Job checkout and package revision | `7d9e6164445012b4796efbf9834c94ad84d89b2a`, GitHub's test merge of base `734ac299` and PR head |
| Git tree shared by test merge and PR head | `23e4976d5d0d4f8ccc3b2daa7f9b952a611f1571` |
| Wasm parent SDK inside the artifact | `wasm/ack-wasm.zip`, 13,653,622 bytes, SHA-256 `ce11c1eef7d1aae77f5dee3b10b54371dd43fe0f60ffba7abffcb6c6c4516d2e` |
| [Portable runner](ack-em-runner-wasm.zip) | 115,700 bytes, SHA-256 `1854b6bc9c653323632e6bf52974f07211c5ffc8773bef0ce1c3e9b4d62a248b` |
| [Linux companion](ack-em-runner-7d9e6164445012b4796efbf9834c94ad84d89b2a-linux-x86_64.tar.gz) | 226,607 bytes, SHA-256 `d227b6fc233b603b4eb96b07b2e756fd50bb5a00a1f227677d422ada8d1b415b` |

The downloaded outer ZIP matched GitHub's SHA-256 and size. All 150 declared files in its parent SDK matched their size and digest. Repackaging this SDK reproduced the portable runner ZIP byte for byte. Its 13 assets also matched the [previous PR-head package](../ack-em-runner-wasm.zip) byte for byte. Their manifests identify different parent builds. The Linux companion matched its original archive and payload checksums.

The replay used the hosted parent to rebuild the three fixture images. Their SHA-256 values matched the retained [EM22](../em22.out), [EM44](../em44.out) and [file and argument](../host-io.out) images. Native Linux and all four hosted engines returned statuses 42, 42 and 0 and the same output. The file case wrote `41 00 42 0a`. Each engine stopped after one instruction at EM byte offset 3. Each browser created six dedicated workers and made zero external requests. The replay receipt equals the hosted receipt in every field except the Node version (24.22.3 locally and 22.16.0 on GitHub). Both used Chromium 151.0.7922.34, Firefox 153.0 and WebKit 26.5.

## Reproduce from the Actions download

In a checkout of the PR source with Node, Python, Playwright 1.62.0 and its three browser engines installed, set `artifact` to the downloaded Actions ZIP and run these commands from the repository root.

```sh
set -eu
echo "7ffacce7960533f15c9139fe78fa1d2c649ff6d563ed2ec42a37243f189b7c90  $artifact" | sha256sum -c -
work=$(mktemp -d)
unzip -q "$artifact" 'wasm/ack-wasm.zip' 'wasm/standalone-em/*' -d "$work"
parent="$work/wasm/ack-wasm.zip"
runner="$work/wasm/standalone-em"
(cd "$runner" && sha256sum -c *.sha256)
python3 scripts/package-wasm-em-runner.py --package "$parent" --output "$work/rebuilt.zip"
cmp "$runner/ack-em-runner-wasm.zip" "$work/rebuilt.zip"
python3 tests/wasm/standalone_em_runner.py --archive "$runner/ack-em-runner-wasm.zip" \
  --parent "$parent" --native-archive "$runner"/*.tar.gz --output "$work/replay"
```

The [checksums](SHA256SUMS) cover the retained packages, original manifests and both execution receipts.
