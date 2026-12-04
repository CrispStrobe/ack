# i51 qualification of the batched ACK driver

The Linux SDK for `52a30d27886396be39b7cadf12fde22974cfb444` compiled five round-six fixtures at four optimization levels for each of five emulated boards. All 100 firmware executions returned zero with exactly `@@FINISHED` followed by newline and NUL on UART and empty stderr. The replay used the archived SDK, sources from that commit and `emu8051-stc` at `df59238dbd557083b1270a1f8d615099431b722a`. The SDK ZIP SHA-256 is `6450715367a59138e2700f0a74e0d5d4bbefaee76fa58979257f34ed3f8a7c1c`. Both entries in its inner checksum file verified. [Hosted SDK](https://github.com/CrispStrobe/ack/actions/runs/47366116562/artifacts/15862206696)

The test used the [previous replay](../replay.py) with its default-optimization cell changed from an omitted flag to explicit `-O0`. The other three cells used bare `-O`, `-O2` and `-O3`. The five inputs were `setjmpvolatile`, `setjmplocal`, `loopentry`, `idata4` and `reset`. A separate `-v -c.e` compile of each input for each board checked the driver stages at `-O0` and `-O1`. All 25 level-zero requests went through `cpp`, `cem` and `decode`. All 25 level-one requests additionally visited `opt` before `decode`. The [focused observations](focused.json.gz) and [50 traces](driver-stages.json.gz) retain the source, image and readable-EM identities.

The [first pass](focused-missing-system-libconfig.json.gz) reached 50 of 100 executions. All 50 level-two and level-three compiler invocations stopped at a missing `libconfig.so.9` host dependency. The full run used the same SDK with Debian `libconfig9` version `1.5-0.4` unpacked locally and its shared library directory on `LD_LIBRARY_PATH`.

## Replay of published firmware

The separate [i51 suite archive](https://github.com/CrispStrobe/ack/actions/runs/47366116562/artifacts/15861497891) matched its published SHA-256, `9c81556a8691d6bb21998ee3395d5c2cd39c85d048fb5c716231b003a99fd3a2`. Its 1,431 distinct entries passed the ZIP CRC check. The replay verified each retained suite image against its case digest, size and Intel HEX record checksums, then executed it on the matching emulated part with its recorded cycle allowance. All 407 images reproduced the hosted exit code and both output streams byte-for-byte.

| Target | Passed | Expected capacity outcomes | Configured skips | Retained images replayed |
| --- | ---: | ---: | ---: | ---: |
| STC12 | 81 | 4 | 0 | 82 |
| STC15 | 82 | 3 | 0 | 82 |
| STC89 | 77 | 7 | 1 | 79 |
| STC15W | 77 | 7 | 1 | 79 |
| MCS51 | 85 | 0 | 0 | 85 |
| Total | 402 | 21 | 2 | 407 |

Five expected capacity outcomes produced executable firmware and account for the difference between 402 passes and 407 observed executions. The RAM-boundary archive contains 45 matching linked objects. In the 30 accepted cases both driver and converter produced images matching their recorded digests. In the 15 above-limit cases both tools returned failure and the archive contains neither output. [Replay counts and runner identity](hosted-firmware-replay.json)
