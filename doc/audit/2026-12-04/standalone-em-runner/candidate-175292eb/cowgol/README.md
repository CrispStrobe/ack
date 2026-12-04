# Cowgol EM44 execution on ACK standalone runners

The packaged Cowgol frontend, backend and linker translated the existing Cowgol signed-arithmetic regression into 5,060 bytes of readable EM. The ACK Wasm compiler encoded, optimized and assembled that module into a 1,863-byte linked EM44 image. Linux x86_64, Node, Chromium, Firefox and WebKit all executed the same image, returned status zero and produced the eleven lines in `edges.good`. The checks cover signed division and remainder for 8-, 16- and 32-bit minima, mixed-sign division and remainder, and 32-bit negation. The browser runs used the extracted standalone runner. Translation and linking ran in Node.

## Revisions and inputs

- [Cowgol regression source and expected output](https://github.com/CrispStrobe/cowgol/tree/5ce58e2fdeb5c579fc8ee22c49e64ffa4df7f361/tests/em). The test also uses the copied [framework include](https://github.com/CrispStrobe/cowgol/blob/5ce58e2fdeb5c579fc8ee22c49e64ffa4df7f361/tests/_framework.coh) and packaged Cowgol runtime. The upstream notice is in `COPYING.cowgol`.
- [Cowgol compiler ZIP](https://github.com/CrispStrobe/cowgol/blob/5ce58e2fdeb5c579fc8ee22c49e64ffa4df7f361/reports/em-browser-20261204/cowgol-em-wasm-tools.zip). This archive has Git blob `f4232b46623275ff845ffc7687d7a7d9bc62daeb` and SHA-256 `246c191388a895826580f00549da50f4b551021d26ff756e2996034842114e76`. Its package manifest identifies [the clean compiler source](https://github.com/CrispStrobe/cowgol/commit/a5d3f6013aa7fe2cfa1761563de622dad2ce7fa1).
- [ACK compiler and standalone runner source](https://github.com/CrispStrobe/ack/commit/175292eb74e96315c3a1f4ee286c06c382ccd584). The exact input archive hashes and observed compiler stages, image bytes, engine versions, output and exit status are recorded in `qualification.json`. ACK received `optimize: 0`; the observed stage list includes `em_opt`.

## Replay

Use Linux x86_64, Node, Python 3 and Playwright with Chromium, Firefox and WebKit installed. Build the ACK compiler ZIP and standalone archives from the linked ACK revision. Supply these archives and the linked Cowgol compiler ZIP to the command below. The replay checks the Cowgol archive and fixture digests, compiles from the copied Cowgol source, writes the generated EM and linked image, and writes new results to `qualification.json` on success.

```sh
python3 replay.py \
  --cowgol /path/to/cowgol-em-wasm-tools.zip \
  --compiler /path/to/ack-wasm.zip \
  --native-runner /path/to/ack-em-runner-175292eb74e96315c3a1f4ee286c06c382ccd584-linux-x86_64.tar.gz \
  --wasm-runner /path/to/ack-em-runner-wasm.zip
```
