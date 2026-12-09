# EM44W W3 optimizer preflight (W2 baseline)

## Model-agreement follow-up

EGO checks each input `mes 2` against the supplied machine description while
converting compact EM, before running optimizer passes. Without `-M`, this
slice introduces no model check. The ACK driver still defaults to EM44's
4/4 description and rejects 4/8 compact EM on that path. For a bounded 4/8
experiment, opt in to the staged description explicitly:

```sh
ACKDIR="$stage" "$stage/bin/ack" -mem44 -Vl8.8p8.8 -O3 \
  "-EGO-M$stage/share/ack/ego/em44w.descr" -c.gk fixture.c
```

Use an absolute `stage` path. The flag selects the optimizer description
only: it does not change preprocessor widths, libraries, assembly or VM
admission, and it does not qualify new optimizer transformations. The staged
4/8 description uses the existing EM44 cost model with no registers.

Run both local gates on the changed build (use fresh output directories):

```sh
python3 tests/wide-model/ego-model-agreement.py --staging "$stage" --workdir "$agreement"
python3 tests/wide-model/ego-preflight.py --model-agreement --wide-dynamic-exec \
  --staging "$stage" --workdir "$witnesses"
```

The second command assembles and executes both outputs, with packed pointer
parameters and two relocated array elements. The wide fixed-index cases exit
50 and 27; the dynamic ones exit 45 and 22. Each pair must agree with the
independent expected status and emit no output. The dynamic gate requires
the bounded `CII` 4-to-8 and `MLI 8` interpreter support. Omit
`--wide-dynamic-exec` only when intentionally reproducing the older refusal.
The run does not qualify all EGO transformations or general wide runtime use.

## Historical W2 receipt

This is a standalone baseline receipt, not a W3 or CI gate. It uses the tools
staged for `9703395e6` read-only and does not build ACK.

```sh
python3 -u tests/wide-model/ego-preflight.py \
  --staging "$baseline_stage" --workdir "$baseline_witnesses"
```

Use a new `--workdir` for each run. The harness retains the exact commands,
compact input/output, decoded EM, images and diagnostics. Exit 0 means the
baseline (including the expected refusal and silent mismatch) reproduced;
77 means a required staged tool or descriptor was missing.

The fixture has two relocated `int *` array elements and a packed
`int, int **, int` call. For 4/8, the callee loads the pointer from byte
4 and the second integer from byte 12; the caller drops 16 bytes. The
fixed index-1 case uses `ads 8` and `loi 8` before reading the selected
integer. A separate index-0 build controls for array selection. Neither C
headers nor libc are involved. `ack -O -c.m` is the peephole-only baseline;
`em_ego -O3` starts with that same compact module. The test descriptor is a
private copy of the staged EM44 descriptor with just `pointer_size = 8`.

| Model | Index | Baseline and EGO output after assembly |
| --- | --- | --- |
| 4/4 | Fixed 1 | Both exit 50 |
| 4/4 | Dynamic 1 | Both exit 45 |
| 4/8 | Fixed 1 | Both exit 50 |
| 4/8 | Fixed 0 | Both exit 27 |
| 4/8 | Dynamic 1 | Both exit 1 with `EM44W shared: unsupported opcode (EM mnemonic 25)` |

**First W3 integration gap: target-model agreement at optimizer entry.**
The stock `ack -mem44 -Vl8.8p8.8 -O3 -v -v -c.gk` trace passes staged
`em44.descr` (4/4) to `em_ego`, while the resulting compact EM declares
`mes 2,4,8`. EGO accepts this mismatch. Feeding the very same 4/8 input
straight to EGO with the stock descriptor and with the private 4/8 copy
produces byte-identical output for the fixed-index witness; this is not an
observed miscompile. `util/ego/share/go.c` admits either size ratio and
`util/ego/share/get.c` reads `mes 2` back into `ws`/`ps`; the ratio check
does not establish that the description agrees with the module. A follow-up
should select a real 4/8 description and test agreement before optimization,
rather than claim that a successful exit under the 4/4 description qualifies
4/8 optimization.

**First hard refusal in the dynamic case: interpreter admission.** The
frontend and EGO both emit `cii` then `mli 8` for scaling the runtime index,
and `em_ass --wide` accepts both modules. W2's shared interpreter rejects
`cii` (mnemonic 25 in generated `em_mnem.h`), before any dynamic indexing runs.
This is a downstream execution-coverage limit, not an EGO regression. The
fixed-index fixture verifies preservation of these operations; it does not
qualify transformations such as strength reduction, inlining, register
allocation, or general 4/8 execution.
