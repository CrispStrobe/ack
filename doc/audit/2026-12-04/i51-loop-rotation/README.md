# Signed loop comparison on the 8051

This replay isolates the code motion reviewed in [#156](https://github.com/CrispStrobe/ack/pull/156).
It runs three hand-encoded 38-byte MCS-51 instruction streams under an independent
80C31 CPU interpreter. The compare subtracts the low bytes, biases both signed
high bytes with XOR 0x80 and subtracts with carry. The loop body counts visits
and increments a 16-bit index. All three streams start with B set to zero.

| Entry or change | Expected body visits | Original top test | Rotated, load B in preheader | Rotated, load B in test |
| --- | ---: | ---: | ---: | ---: |
| Normal, 0 to 3 | 3 | 3 | 3 | 3 |
| Enter at the increment, 0 to 3 | 2 | 2 | 0 | 2 |
| Normal, −258 to −255 | 3 | 3 | 3 | 3 |
| Enter at the increment, −258 to −255 | 2 | 2 | 0 | 2 |
| Normal, start equal to limit | 0 | 0 | 0 | 0 |
| Enter at the increment, start equal to limit | 0 | 0 | 0 | 0 |
| Normal, change bound from +3 to −253 after one iteration | 1 | 1 | 3 | 1 |

The first alternate entry bypasses the preheader. The back edge then sees
B=0 where the high byte of the limit requires 0x80. In the final row the CPU
harness changes the bound's high byte before the next condition. A fresh
load observes the new value.

The program bytes, start state, stop address and expected results are in
[replay.mjs](replay.mjs). Its 21 executions check the instruction sequences.
The [C regression](https://github.com/CrispStrobe/ack/blob/d7f1b1af91b3de222c224136387dfd8366c3846f/mach/i51/tests/loopentry.c)
and the actual compiler, linker and five-target emulator runs are tracked
separately in the [candidate checks](https://github.com/CrispStrobe/ack/pull/156/checks).

## Reproduction

Download the [CPU source at the tested revision](https://github.com/AndersBNielsen/ABN8051/blob/1a0dac884600ee2f2ba15431cae7389208f049a1/emulator/emu/cpu8051.js)
and run `node replay.mjs /path/to/cpu8051.js`. The script verifies its Git
blob identity before loading it. The CPU implementation remains an external
input. The case loop and the core were exercised in V8. The Node file loader
was not exercised in that run.
