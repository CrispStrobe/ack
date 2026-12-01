# 8080 range checks and resumable traps — 2026-12-01

## Result

Word-sized signed range checks now execute on the ACK 8080 backend, including
dynamic word-size operands. CP/M and the Z80 benchmark runtime use the same
trap-number convention as the backend and generated exception wrappers.

The final native CPU gate passed all **32 cells**: two platforms, `-O0` and
`-O1`, fixed ranges, dynamic ranges, direct traps, and generated trap wrappers,
each with a deliberately incorrect expectation as a negative control. This
is emulator execution of the generated target machine code, not a physical
hardware result. The public Wasm API companion is
`tests/wasm/i80-ranges.mjs`; this report does not count it as executed until a
matching packaged-build receipt is supplied.

## Defects and repairs

`mach/i80/ncg/table` accepted `rck` but generated no instructions. The fixed
word-size case now calls `.rck`; a nonconstant size calls `.rckv`, which checks
for the supported two-byte word size and raises `EILLINS` for another size.

The existing range helper also consumed the checked value and stored its
return address and caller register in shared scratch globals. A resumable
trap handler can call another EM procedure, which overwrites those globals.
The helper now preserves the value, caller BC and return address on its
stack. It checks the signed lower and upper bounds, calls the range trap if
needed, and returns with the original checked value still on the evaluation
stack. A handler can resume, make nested runtime calls, and reinstall itself
without corrupting the caller.

Both platform `.trp` entries previously overwrote A with L even though the
code generator and generated exception wrappers pass the trap number in A.
They now zero-extend A, push the trap argument expected by EM handlers, and
preserve the correct stack shape for ignored and resumed traps. The existing
one-shot handler clearing and ignore-mask behavior remain exercised.

The unconditional 8080 skip in `tests/plat/core/rck,e,.e` was removed. The
existing CP/M and Z80 benchmark core, bug and Modula-2 suites then passed;
their local build log contains 330 successful build/test steps.

## Regression design and evidence

`scripts/test-i80-ranges.py` generates independent expectations using Python
signed inclusive comparisons and mask membership. Each positive range
program covers 266 range vectors, including signed extrema and values on
both sides of zero, with 201 resumable range traps. Dynamic sizes are returned
by an EM procedure rather than supplied as a constant that an optimizer can
fold. The handler checks its argument and previous handler, reinstalls
itself, performs nested multiplication and a nested valid range check, and
then resumes. Caller local and evaluation-stack sentinels detect corruption.

The direct-trap program covers 11 vectors, including ignored traps 1, 2 and
15 and unignorable traps 16, 20 and 63. A separate generated range-error
wrapper checks the machine/runtime ABI. Each negative control changes one
expected answer and must emit the exact failure marker. A crash, timeout,
unexpected diagnostic or wrong exit status cannot count as success.

Exact receipts are stored under
[`audit/2026-12-01/i80-ranges`](audit/2026-12-01/i80-ranges/):

| Receipt | Scope | Observed result |
|---|---|---|
| `baseline.json.gz` | Before repairs; fixed range, trap and wrapper controls | All 12 positive cells failed; all 12 deliberately wrong expectations produced the failure marker |
| `final.json.gz` | Repaired fixed and genuinely dynamic range, trap and wrapper controls | All 16 positive and 16 negative-control cells passed |
| `manifest.json` | Receipt hashes and revision metadata | Includes compressed and original JSON SHA-256 values |

The JSON retains exact commands, generated-source hashes, compiler/archive
and emulator hashes, artifact sizes and hashes, expected output and raw
stdout/stderr. These working trees were dirty when measured: the recorded
revision is context, while the per-input hashes identify what actually ran.
The gate compares those hashes again on completion and rejects an input
change during qualification. An earlier interrupted/racing build receipt
was rejected by that guard and is not included as qualifying evidence.

## Reproduction

Build native ACK with CP/M and Z80 benchmark stages and both emulator targets,
then run:

```sh
python3 scripts/test-i80-ranges.py \
  --staging .obj/i80-build/staging \
  --emu .obj/i80-build/plat/cpm/emu/+emu/emu \
  --z80-emu .obj/i80-build/plat/z80bench/emu/+emu/emu \
  --output .obj/i80-ranges-final
```

The output directory must be fresh. For the unmodified baseline, pass
`--without-dynamic`, because that old backend cannot compile the genuinely
dynamic form. To check a built Wasm package, run:

```sh
node tests/wasm/i80-ranges.mjs \
  --package .obj/wasm/package \
  --staging .obj/wasm/native/staging \
  --emu .obj/wasm/native/plat/cpm/emu/+emu/emu \
  --output .obj/wasm/i80-ranges
```

That companion uses seven Pascal subrange values at both optimization
levels, requires native/public-Wasm compiler byte identity, and executes
both the native CP/M runner and public Wasm CP/M runner. CP/M fatal Pascal
errors return through warm boot with host status zero, so the oracle requires
the exact range diagnostic and rejects arbitrary nonzero or timeout results.
