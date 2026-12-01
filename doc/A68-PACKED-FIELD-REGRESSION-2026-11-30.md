# CPEM packed field alignment — 2026-11-30

The full EM interpreter exposed a real error in the recovered CPEM field
layout: a two-byte field after an odd number of character fields was placed
at an odd byte offset, although the generated `LOI 2`/`STI 2` operations
require two-byte alignment. The actual Algol compiler failed when
`ROUTNNT` stored a short field at offset 19. Linux i386 had tolerated that
misaligned access.

CPEM now aligns packed subword fields to their actual access width. Full
word and larger fields retain their word alignment. This preserves the
40-byte ROUTN size by using existing padding before its next pointer.
The five initialization passes and actual compiler are regenerated with
the same repaired layout. The strict interpreter's checks are retained.

An independent packed-record fixture mixes character, signed-short and
full integer fields in a three-element array. The repaired compiler's
load image executes with exact `CPEM packed fields OK` output. Changing
the expected sum emits precisely `FAIL packed sum` before that final line.
The previous compiler's image traps on the first unaligned short store.
Commands, source/tool hashes and all three receipts are preserved in
[audit/2026-11-30/cpem-packed/index.json](audit/2026-11-30/cpem-packed/index.json).

This control also exercises a nonzero array lower bound. It runs with the
separately repaired full EM interpreter array check, which compares the
normalized index to the descriptor's upper-minus-lower span.

```sh
python3 scripts/test-cpem-packed.py \
  --staging /path/to/em44-staging \
  --compiler /path/to/repaired/cpem-linux386 \
  --baseline-compiler /path/to/preceding/cpem-linux386 \
  --runner /path/to/qemu-i386 \
  --interpreter /path/to/em_int \
  --output /path/to/generated/packed-controls
```
