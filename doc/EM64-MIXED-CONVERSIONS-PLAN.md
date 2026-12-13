# Mixed signed/unsigned conversions in full EM

**Status: CUI integrated and qualified; CIU implemented, qualification pending.**
This handoff scopes the next
[P0-5 increment](../PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1).
The [CUI operation guide](EM64-UNSIGNED-TO-SIGNED-CONVERSIONS.md) and
[integration receipt](audit/2026-12-13/em64-cui-integration.json) record its
source, behavior and completed qualification. The original source analysis
at `720a039eedeb062d4ffa9d570bc9e973cda91be8` is retained in history.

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

## Next increment: CIU

The [CIU implementation and operation guide](EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md)
implements the policy and repairs below. The regression and native/public
workflow gates are present; completed source-bound qualification is still
required before this increment is recorded as delivered. The observations
below describe the unchanged predecessor, not the corrected implementation.

### Preserve the existing raw-EM value policy

Retain source-width zero extension for widening raw `CIU` as an explicit
compatibility choice. The current interpreter's `upop(2)` path, the shared
CIU/CUU routine in [i86](../mach/i86/libem/cuu.s), CIU-to-CUU lowering in
[i386](../mach/i386/ncg/table), and the explicit no-sign-extension comment in
[m68020](../mach/m68020/ncg/table) support that choice. Equal-width CIU
preserves bits; narrowing keeps low destination bits. The new implementation
must extend this behavior to eight bytes with exact unsigned operations and
representable host conversions.

The [retained successor observations](audit/2026-12-13/em64-ciu-followup.json)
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

### Repair width dispatch and the optimizer together

The retained observations identify two concrete gaps in unchanged CIU code:

- [`DoCIU`](../util/int/do_conv.c) still dispatches through
  `10 * oldsize + newsize`. Malformed `3 -> 14` is accepted as `4 -> 4` on
  all three classic models and all three tested routes. Read unsigned
  model-word widths, validate each independently, and reject invalid widths
  with `EILLINS` before reading the source. Preserve whole-word widths
  `2, 4, 8` on EM22/EM24 and `4, 8` on EM44; do not adopt CII's additional
  subword-source policy.
- Both [compact optimizers](../util/opt/patterns) fold the EM44 sequence
  `loc 13; loc 4; loc 8; ciu` to `ldc 13`. The full interpreter rejects the
  resulting eight-byte LDC. At the observed source, plain `CIU 4 -> 8` also
  remains unsupported: the plain image fails at CIU, and the optimized image
  fails at LDC. Enabling CIU alone would therefore leave this
  optimized form broken. Restrict this LDC fold to destinations of at most
  four bytes, as in the existing CII restriction, preserving the valid
  EM22/EM24 `2 -> 4` optimization. Retain direct-LDC and
  runtime-width controls so the regression distinguishes the two causes.

### Acceptance for the CIU increment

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

The successor observations document predecessor behavior and failure causes.
They do not qualify the new CIU implementation; retain its own execution and
artifact receipts separately.

## Separate backend discrepancies

[i51 lowering](../mach/i51/be/be.c), its
[constant folder](../mach/i51/be/fold.h) and
[conversion runtime](../mach/i51/libem/conv.s) treat CIU as sign-extending;
the [Z80 interpreter](../mach/z80/int/em.s) also shares CII's sign-extension
path. Record and qualify those target discrepancies separately. They do not
justify silently changing the full interpreter's existing raw-CIU behavior.
