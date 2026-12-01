# i386 frame register preservation regression — 2026-11-30

The i386 NCG kept saved `lor 0` values as deferred references to EBP across
`str 0`, which changes EBP. A later use read the replacement frame instead
of the frame saved by the EM program. The historical Algol 68 runtime
exposed this in `ESTART0` while copying its parent frame into global data:
the generated program returned through the wrong frame before output.

The `str 0` rule now flushes the operand stack before changing EBP, using
the same `STACK` barrier already present on the `str 1` rule. This preserves
the EM values while retaining the existing register assignment.

## Executed controls

`scripts/test-i386-frame.py` builds four independent EM functions and checks
them from a C caller: switching to a literal global address, switching to a
passed address, comparing the original and restored frame address, and the
actual parent-frame copy sequence used by Algol 68. All four passed under
QEMU i386 at O0 and O1 with exact output and exit status. Changing the first
expected value caused exactly one observable failure and exit 1 at each
optimization. Recompiling the same sources with the preceding INN-corrected
backend, before this frame fix, crashed at both optimization levels.

The source-bound command, tool, input, and executable hashes are preserved in
[audit/2026-11-30/i386-frame/index.json](audit/2026-11-30/i386-frame/index.json)
and its compressed qualification record. These results qualify this backend
regression; the larger Algol 68 runtime is tested separately.

```sh
python3 scripts/test-i386-frame.py \
  --staging /path/to/ack/staging \
  --backend /path/to/repaired/ncg \
  --baseline-backend /path/to/preceding/ncg \
  --qemu /path/to/qemu-i386 \
  --output /path/to/generated/frame-regressions
```
