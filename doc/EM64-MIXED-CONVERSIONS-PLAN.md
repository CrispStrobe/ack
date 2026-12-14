# Mixed signed/unsigned conversions in full EM

**Status: CUI and CIU integrated and qualified.**
This record preserves the completed mixed integer-conversion increments in
[P0-5](../PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1) and
their predecessor analysis. The
[CUI operation guide](EM64-UNSIGNED-TO-SIGNED-CONVERSIONS.md) and
[CIU operation guide](EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md) link their
separate source, execution, artifact and integration receipts. The following
increment covers [CIF/CUF](EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md).
The original source analysis at
`720a039eedeb062d4ffa9d570bc9e973cda91be8` is retained in history.

## CUI checkpoint

[#361](https://github.com/CrispStrobe/ack/pull/361) implements unsigned-to-signed
conversion at head `cac7ad18f6b1cb816b8e531e287c58339168e862`, tree
`dab5bf9163e23246453c7ca1dd099812a7f1a867`.
Merged at `1930015978b2eefc1604996658505b2b3efb3d32` with the same complete tree.
Its full push build passed 126 Linux steps. Both native long32/long64 profiles
passed 891 checks, and the actual downloaded Linux SDK passed a fresh
804-check replay. The guide links the full receipts, optional predecessor
controls and independent source/image/oracle comparisons.
All 11 required exact64 public Node, Chromium, Firefox and WebKit gates
passed before the merge; see the [public gate receipt](audit/2026-12-13/em64-cui-wasm.json)
for the completed merge gates and original-artifact audit. The broader Wasm
workflow passed; each of four engines has 517 observed EM22/44 executions,
275 explicit EM24 refusals and four controls, bound to the reviewed package
and both retained native fixture profiles.

Preserve independently validated whole-word widths, exact unsigned range
checks against the signed destination maximum, equal-width overflow traps,
masked/unchecked low bytes and the established handler stack contract.
The CUI suite covers EM22/24/44 through plain assembly and both compact
optimizers. Its public replay retains EM22/44 execution and EM24 refusal.
The former `cui8` refusal controls now use unsupported `cui16` widths.

## CIU checkpoint

[#363](https://github.com/CrispStrobe/ack/pull/363) implements signed-to-unsigned
conversion at qualified head `4160067e1ef91a4ac9ec4321be9442f726d28228`, tree
`77f1ebda503fad758524517b3ae6d1dc62be57f1`. It merged at
`fb95991ad29a27a04963dd05387fed8553d78a9a` with that complete tree. The
[operation guide](EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md) and
[integration receipt](audit/2026-12-13/em64-ciu-integration.json) retain the
completed full-build, native, installed-SDK and pinned public-runner gates,
including the corrected fixture/core ignore-mask contract. All 12 required
public gates passed before the merge. The [original public artifact audit](audit/2026-12-14/em64-ciu-corrected-public-followup.md)
verified all four engines after workflow completion. The original
public harness failure and its source receipts remain distinct from the
corrected head's qualification.

The sections below preserve the compatibility decision, predecessor
observations and acceptance requirements for this delivered increment.

### Raw-EM compatibility policy

The full interpreter retains source-width zero extension for widening raw
`CIU` as an explicit compatibility choice. The predecessor interpreter's
`upop(2)` path, the shared
CIU/CUU routine in [i86](../mach/i86/libem/cuu.s), CIU-to-CUU lowering in
[i386](../mach/i386/ncg/table), and the explicit no-sign-extension comment in
[m68020](../mach/m68020/ncg/table) support that choice. Equal-width CIU
preserves bits; narrowing keeps low destination bits. The delivered
implementation extends this behavior to eight bytes with exact unsigned
operations and representable host conversions.

The [retained predecessor observations](audit/2026-12-13/em64-ciu-followup.json)
at source `cac7ad18` include 63 raw-EM executions, three decoded frontend
outputs and six successful C executions at `-O0`/`-O1`. On EM22/EM24, a
two-byte `-1` has these distinct results:

| Instruction sequence | Four-byte bits | Unsigned result |
| --- | --- | ---: |
| Raw `CIU 2 -> 4` | `0x0000ffff` | 65535 |
| `CII 2 -> 4`, then `CIU 4 -> 4` | `0xffffffff` | 4294967295 |

The [ANSI frontend](../lang/cem/cemcom.ansi/conversion.c) already performs
signed widening with CII before an equal-width CIU. Preserve this division
of responsibility. The decoded narrow C conversions and their executions
verify the existing sequence; they do not qualify eight-byte CIU or enable
C `long long` in the default EM descriptors.

This policy is not a normative prose-spec requirement. The
[instruction list](em/assem.nr) marks CUI as checked and CIU as unchecked;
the [type representation prose](em/types.nr) does not settle negative CIU
widening. The [defining interpreter](em/em.i), identified by
[READ_ME](em/READ_ME) and derived from [int/em.p](em/int/em.p), rejects a
double-word CIU destination rather than defining that widening.

### Width-dispatch and optimizer repairs

The retained observations identify two gaps at predecessor source `cac7ad18`:

- The predecessor `DoCIU` dispatched through `10 * oldsize + newsize`.
  Malformed `3 -> 14` was accepted as `4 -> 4` on all three classic models
  and all three tested routes. The delivered
  [`DoCIU`](../util/int/do_conv.c) reads unsigned model-word widths, validates
  each independently, and rejects invalid widths with `EILLINS` before
  reading the source. Whole-word widths remain `2, 4, 8` on EM22/EM24 and
  `4, 8` on EM44; CII's additional subword-source policy is not adopted.
- Both predecessor compact optimizers folded the EM44 sequence
  `loc 13; loc 4; loc 8; ciu` to `ldc 13`. The full interpreter rejects the
  resulting eight-byte LDC. At the observed predecessor source, plain
  `CIU 4 -> 8` also refused: the plain image failed at CIU, and the optimized
  image failed at LDC. The delivered [optimizer guard](../util/opt/patterns)
  restricts this fold to destinations of at most four bytes, as in the CII
  restriction, preserving the valid EM22/EM24 `2 -> 4` optimization.
  Direct-LDC and runtime-width controls distinguish the two causes; direct
  eight-byte LDC support is unchanged.

### Retained acceptance for CIU

The regression and hosted gates retain these requirements:

- Implement and test legal width pairs, including equal-width `8 -> 8`,
  unsigned maxima and values beyond `2^53`. Use independent integer/raw-byte
  expectations and preserve raw zero extension, low-byte narrowing and the
  frontend's CII-before-CIU behavior.
- Exercise immediate and runtime widths through plain assembly, `em_opt`
  and `em_opt2`. Require malformed-width refusals, the EM44 LDC regression,
  stack sentinels, narrowing/round-trip effects, partial stores, function
  results, first-trap order and deliberately incorrect expectations.
- Preserve CIU's unchecked value conversion: legal values do not raise
  CUI's signed-destination `ECONV`. Invalid widths remain observable with
  TEST clear or `ECONV` masked. Keep predecessor and unchanged narrow
  controls, and record tool, source and image identities.
- Require the actual head's full push build, native long32/long64 gates and
  pinned public Node, Chromium, Firefox and WebKit replay. Keep the public
  EM24 refusal, EM44W admission and compact-runner admission unchanged.
- Keep default C `long long` enablement, integer/floating conversions,
  formatting and serialization as separately scoped work.

The predecessor observations document earlier behavior and failure causes.
The delivered CIU implementation has its own execution and artifact receipts
in the operation guide; these histories remain separate.

## Next increment: CIF and CUF

The [integer-to-floating conversion plan](EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md)
extends `CIF` and `CUF` to eight-byte integer sources, validates both widths
independently, and guards the zero-fold optimizer rule. It requires a
single rounding to the destination binary32/binary64 precision with an
independent integer/IEEE-byte oracle. Default C `long long` enablement,
`CFI`/`CFU`, `CFF` repairs, formatting and exact serialization retain their
separate requirements.

## Separate backend discrepancies

[i51 lowering](../mach/i51/be/be.c), its
[constant folder](../mach/i51/be/fold.h) and
[conversion runtime](../mach/i51/libem/conv.s) treat CIU as sign-extending;
the [Z80 interpreter](../mach/z80/int/em.s) also shares CII's sign-extension
path. Record and qualify those target discrepancies separately. They do not
justify silently changing the full interpreter's existing raw-CIU behavior.
