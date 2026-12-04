# Native i51 qualification on 4 December 2026

On Linux x86-64, all 100 focused firmware executions passed at ACK commit
`6a41c1831e5ef7e131631cef1f0bfed50eb09b43`, tree
`68901540024a4a19b34e27b05e90c1eb4bef9e57`. The working tree had no
tracked modifications. Each case returned status zero, wrote exactly
`@@FINISHED` followed by a newline and a NUL byte on the emulated UART, and
produced empty stderr. This includes 20 runs of the volatile-argument
regression from #150. The five fixtures were `setjmpvolatile`, `setjmplocal`,
`loopentry`, `idata4`, and `reset`. Each ran on all five boards with omitted
optimization flags (level zero), bare `-O`, `-O2` and `-O3`.

The five full native i51 suites also passed on this commit. They used the
arguments in the Linux job's `Native 8051 test suite` step.

| Target | Passed | Expected capacity outcomes | Configured skips |
| --- | ---: | ---: | ---: |
| STC12 | 81 | 4 | 0 |
| STC15 | 82 | 3 | 0 |
| STC89 | 77 | 7 | 1 |
| STC15W | 77 | 7 | 1 |
| MCS51 | 85 | 0 | 0 |
| Total | 402 | 21 | 2 |

The native SDK was built from this commit using GCC 14.2.0 and all 5,203 Ninja
actions for the five platforms. The configured Makefile selected only these
platforms. These commands reproduce the configuration from an ACK checkout
with the documented build dependencies available.

```sh
sed 's/^PLATS = all$/PLATS = stc12 stc15 stc89 stc15w mcs51/' Makefile > /tmp/ack-i51.Makefile
make -f /tmp/ack-i51.Makefile AB_SANDBOX=no .obj/build.ninja
ninja -j3 -f .obj/build.ninja plat/stc12/+all plat/stc15/+all plat/stc89/+all plat/stc15w/+all plat/mcs51/+all
```

The emulator was compiled with the Linux job's GCC command and ACK adapter
from the commit above, using emulator sources archived from the pinned Git
commit `df59238dbd557083b1270a1f8d615099431b722a`. Its SHA-256 was
`846754c9900cee4932418b28605098605928f6be801f429f14e9cb06c3b2644e`.

Run `python3 replay.py --help` for the focused replay. The compressed JSON
files retain compiler and emulator identities, exit results and firmware
hashes. Each full-suite report preserves the corresponding native harness's
case classifications and command records. The focused report also records
expected and observed UART bytes for each case. The firmware binaries were
temporary build products. These results cover the five emulated i51 platforms.
