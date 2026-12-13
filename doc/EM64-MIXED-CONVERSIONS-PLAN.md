# Mixed signed/unsigned conversions in full EM

**Status: CUI implemented, qualification pending; CIU remains planned.**
The original source analysis used
`720a039eedeb062d4ffa9d570bc9e973cda91be8`. This handoff scopes the
[P0-5 increments](../PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1).
The [CUI operation guide](EM64-UNSIGNED-TO-SIGNED-CONVERSIONS.md) records the
implementation and acceptance requirements; it does not yet claim hosted
qualification.

## First increment: CUI

Unsigned-to-signed [`DoCUI`](../util/int/do_conv.c) now validates each width
independently before touching the value. The predecessor supported only two-
and four-byte cases and dispatched through `10 * oldsize + newsize`, where
malformed `3 -> 14` aliases valid `4 -> 4`. Unsigned model-word widths reject
negative encodings without overflowing signed host arithmetic; invalid
widths raise nonreturnable `EILLINS` before reading the source. `DoCIU` still needs its separate
width-validation and eight-byte implementation.

Preserve the mixed conversions' whole-word policy when extending to eight
bytes: source and destination widths `2, 4, 8` on EM22/EM24 and `4, 8` on
EM44, matching the existing [CUU policy](EM64-UNSIGNED-CONVERSIONS.md).
Do not silently import CII's additional subword-source policy. The
[ANSI frontend](../lang/cem/cemcom.ansi/conversion.c) already promotes unsigned
subword operands to a word before emitting CUI.

CUI must compare the unsigned input against the destination's signed maximum,
including equal-width conversions. With TEST enabled and `ECONV` unmasked,
out-of-range values must trap; masked or unchecked conversions retain the low
destination bits. Use exact unsigned 64-bit operations and representable
host conversions, including on long32 hosts.

Qualification must cover immediate and runtime widths across EM22/24/44,
signed boundaries, unsigned maxima and values beyond `2^53`. Use independent
integer/raw-byte oracles through plain assembly, `em_opt` and `em_opt2`;
check malformed-width aliases, stack sentinels, narrowing/round-trip effects,
first-trap ordering and function-return-area invalidation. Preserve the
[CII trap contract](EM64-SIGNED-CONVERSIONS.md): a checked conversion consumes
its size words and source before the handler, and `RTT` resumes without a
conversion result. Include checked, SIM-masked, TEST-clear and returning-handler
cases, plus deliberately wrong oracles and predecessor controls. Update the
intentional `cui8` refusal controls in
[em64-unsigned.py](../tests/wide-integers/em64-unsigned.py) and
[em64-values.py](../tests/wide-integers/em64-values.py) only with the qualified
implementation.

Before integration, require the actual PR head's full push build, native
long32/long64 checks and the pinned public Node/browser exact64 gates. Keep
EM44W and compact-runner admission unchanged unless separately qualified.

## Second increment: CIU

Retain source-width zero extension for raw widening `CIU` as an explicit
compatibility choice. This is supported by the current full interpreter's
`upop(2)` path, the shared CIU/CUU routine in
[i86](../mach/i86/libem/cuu.s), CIU-to-CUU lowering in
[i386](../mach/i386/ncg/table), and the explicit no-sign-extension comment in
[m68020](../mach/m68020/ncg/table). Equal-width CIU preserves bits; narrowing
keeps low destination bits. Qualify its width validation and optimizer/stack
behavior separately after CUI.

The [ANSI frontend](../lang/cem/cemcom.ansi/conversion.c) supplies signed
widening with CII before an equal-width CIU. For a two-byte `-1` on EM22/EM24:

| Instruction sequence | Four-byte bits | Unsigned result |
| --- | --- | ---: |
| Raw `CIU 2 -> 4` | `0x0000ffff` | 65535 |
| `CII 2 -> 4`, then `CIU 4 -> 4` | `0xffffffff` | 4294967295 |

This choice is not a normative prose-spec requirement. The
[instruction list](em/assem.nr) marks CUI as checked and CIU as unchecked;
the [type representation prose](em/types.nr) does not settle negative CIU
widening. The [defining interpreter](em/em.i), identified by
[READ_ME](em/READ_ME) and derived from [int/em.p](em/int/em.p), rejects a
double-word CIU destination rather than defining that widening.

## Separate backend discrepancies

[i51 lowering](../mach/i51/be/be.c), its
[constant folder](../mach/i51/be/fold.h) and
[conversion runtime](../mach/i51/libem/conv.s) treat CIU as sign-extending;
the [Z80 interpreter](../mach/z80/int/em.s) also shares CII's sign-extension
path. Record and qualify those target discrepancies separately. They do not
justify silently changing the full interpreter's existing raw-CIU behavior.
