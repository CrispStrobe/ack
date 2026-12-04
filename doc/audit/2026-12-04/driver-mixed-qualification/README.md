# Native mixed-module and optimization qualification

The combined source tree was `f6b6d7f5966194de05add1f2d0babd53d8b773ea`.
[PR #165 at b51be87a](https://github.com/CrispStrobe/ack/commit/b51be87a8e485152d4c91c8e735dae7595f6d71f)
changes only PLAN.md and the shared roadmap relative to that tree. It contains the
original driver, native-wrapper and delivered #151 histories.

The C/EM driver, required stages, startup modules, libraries, full interpreter
and both ACK emulators were built from the combined source. The execution
suite used QEMU for Linux i386 and the pinned DOSBox-X dependency for DOS.

| Check | Result |
| --- | --- |
| Driver stage selection, output bytes, guest stdout, stderr and status | 16 EM22/44 executions and four optimizer selection controls passed. Explicit zero matched omission. Bare `-O` exercised the optimized path. |
| Native external-EM wrapper | 10 unit groups and 150 live checks passed. The suite included 60 direct-driver byte comparisons and 60 mixed C/EM guest executions across EM22, EM44, Linux i386, CP/M, pc86 and DOS 8086. All four relative temporary-directory variants passed. |

`source.json` records tool hashes and the hashes of the uncompressed observations.
Decompress the two JSON reports with `gzip -dc` to inspect the commands, raw
observations and DOS provisioning. Reproduce the gates with
`scripts/test-driver-optimization.py` and `tests/external-em/check.py` and the
SDK and emulator arguments documented in [the external-EM guide](../../../EXTERNAL-EM.md).

The public Node compiler/runner suite also passed 42/42 checks, including
omission, explicit zero and level one compared with the fresh native SDK.
For this modular test the Wasm driver and full interpreter were rebuilt
from the combined sources, and the JavaScript adapters came from that tree.
The other compilation stages and runtime libraries came from retained package
`ef95f1f1`. `wasm-composition.json` records each override, and
`wasm-external-em.json` records the observations. The first local Node process
ended with status 137 during execution. Repeating the same suite with a smaller
Node heap completed all 42 checks. Full clean-package qualification runs
separately on the combined PR.
