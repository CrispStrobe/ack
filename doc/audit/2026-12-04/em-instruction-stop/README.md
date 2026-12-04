# Full EM instruction-limit diagnostics

[PR #166](https://github.com/CrispStrobe/ack/pull/166) exposes the count and
next EM text byte offset when a budget ends a run. Source checkpoint
[`03e40c15`](https://github.com/CrispStrobe/ack/commit/03e40c15a1023840417a8eb61c12ed43bbad60e9)
and the local commit recorded in `hosts.json` have the same Git tree,
`88aae31000a812edcfefeb5b1515f713db47c380`.

| Run | Evidence |
| --- | --- |
| Native | 27 checks in `native.json`, including exact stops in disassembled code and after a handled guest trap. The runtime-linked fixture exited at instruction 816 and stopped before exit at 815. |
| Public runner in Node, Chromium, Firefox and WebKit | 15 executions per host in `hosts.json`. The four fixtures cover EM22/44, native-checked PC values, returning from a trap handler, normal guest status 152 and reusing a runner after a stop. |
| Public compiler/runner Node suite | All 40 checks in `node-external-em.json` passed with native reference bytes, CP/M, pc86 and Linux i386 execution. `composition.json` identifies the retained compiler package and the exact source overrides used for this modular check. |

The focused browser package used a newly compiled interpreter from 47 Wasm
objects and the current public runner modules. `hosts.json` records the stage
hashes and browser versions. The first Chromium launcher lacked its executable;
`hosts-system-chromium.json` retains that observation. The successful Chromium
run used its installed headless shell. The complete release-package gate runs
separately on GitHub.

To replay the browser checks, install Python Playwright and its three engines,
then run from this directory with paths to the source checkout and the directory
containing its built `stage-em-int.mjs` and `stage-em-int.wasm`:

```sh
python hosts.py --source "$ACK_SOURCE" --stage "$ACK_WASM_STAGES" --inputs . --output hosts-replay.json
```

The native fixture generator and oracle live in `scripts/test-em-int-budget.py`.
The images here are the four inputs actually read by the browser replay.
