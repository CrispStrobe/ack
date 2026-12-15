# Turbo51 trap linkage preflight

The STC12 Example 4 image is 1,714 bytes at `-O -Rpc-T`. A global
silent-exit shim saves 76 bytes. It breaks an installed handler, a trap mask
and the indirect SFR address guard. A local `Random(n)` experiment removes
`.trap` from the Example 4 map and keeps its hardware checks. It saves 83
bytes and increases the lean random benchmark by 24.5%. T51-2 remains
open pending a specialization that meets the size and cycle requirements.

## What Example 4 links

The [source frontend](../lang/pc/comp/code.c) implements `Random(n)` with
[`_rndm`](../lang/pc/libpc/rnd2.c). It rejects nonpositive bounds by
returning zero. Its positive unsigned remainder links `.rmu2`, which
calls [`.udiv16`](../mach/i51/libem/arith2.s). The latter links
`.trap` for its general divide-by-zero path. None of the checked
set, array or range helpers in [sets.s](../mach/i51/libem/sets.s)
appears in this link map. Explicit `{$R+}` and other compiled objects
can still require those helpers in other `-T` links.

The Example 4 image also links [`.dpwin`](../mach/i51/libem/stack.s)
and [`.sfrwin`](../mach/i51/libem/copy.s). These independently call
[`.trapu`](../mach/i51/libem/trap.s) for invalid indirect SFR addresses.
The [platform fatal path](../mach/i51/libem/start.s) prints the trap number
and ends the program. Pascal's `-T` startup leaves out its default
handler. A separately compiled object can still install or mask a trap.

| STC12 link | Image bytes | Relevant map symbols |
| --- | ---: | --- |
| Current compiler and SDK libraries | 1,714 | `.rmu2`, `.udiv16`, `.trap`, `.trapu`, `.fatal`, `.dpwin`, `.sfrwin` |
| Experimental shared-exit shim | 1,638 | `.trap` and `.trapu` alias the same four-byte shim. `.fatal` drops out. |
| Experimental positive-bound remainder in `_rndm` | 1,631 | `.trapu`, `.fatal`, `.dpwin`, `.sfrwin`. `.rmu2`, `.udiv16` and `.trap` drop out. |

## Runtime controls

An original Pascal main calls an external assembly object. That object
installs a handler with `.sig` and raises trap 6. The handler emits
`6`, then execution resumes and emits `R`. The object sets mask bit 6
with `.sim`, raises trap 6 a second time, and emits `M` after the trap
is ignored. Both normal and lean Pascal links produce UART bytes
`36 52 4d 00`, including the platform's exit-status byte. A mask-only
probe emits `4d 00`. The shared shim produces `00` in both cases.
A separate external object calls `.dpwin`
with DPTR `0xff80`. It produces `15 ee` on both the standard runtime
and the remainder experiment. The shared shim again produces only `00`.

The remainder experiment replaces only the expression in `_rndm` after
the existing `n > 0` guard. The generator produces at most `0x7fff`.
Starting at bit 14, each iteration doubles the partial remainder, adds the
next input bit and subtracts the divisor if the partial remainder reaches it.
At each step the old remainder is less than the positive signed 16-bit
divisor, so doubling and adding one fits in unsigned 16-bit arithmetic.
Other callers retain the original checked division helpers.

Both Pascal link modes match an independent 32-bit LCG oracle for bounds
`0`, `-1`, `1`, `2`, `26` and `32767`, and the checksum of 200
further `Random(26)` calls. They print `0, 0, 0, 0, 4, 22117, 2369`
on separate lines. The remainder experiment preserves both mixed-object
trap results.

| Random benchmark | Standard runtime cycles | Experimental remainder cycles |
| --- | ---: | ---: |
| `-Rpc-T` | 240,384 | 299,200 |
| Standard Pascal | 253,184 | 312,064 |

## Source and replay scope

- The verified Darwin Intel rehearsal SDK at
  `891e676b8a97a133aae49a0d0fa030cb2c0bb7a4` has archive SHA-256
  `16dd7f664bb90c7a875cda821f63445d145f09a6798a7a1765255819e6314621`.
  The current-source replay replaces only `em_pc` with the focused Darwin
  ARM64 build from `3ba8744639bc98b450f7f1504696e84a5f11d5f0`, SHA-256
  `a7799ccdd4e3293783c51008b84408f99e98e29aad1d84c5ba7e1e74e30e33e1`.
  STC descriptors, code generation, linker and runtime sources match
  between these revisions.
  [Release stage receipt](audit/2026-12-15/rc1-attempt3-partial-stage.json)
- The native emu8051-stc C runner uses emulator source
  `df59238dbd557083b1270a1f8d615099431b722a`, the pin from
  [C/C++ CI](../.github/workflows/ccpp.yml). Its SHA-256 is
  `a8bf73f0f6fe31d192b54ece4a6f160bee11df77c39ac761744f8e21255d99ac`.
  The STC12 probes used part zero and a ten-million-cycle budget.
  The current frontend with unmodified SDK libraries passed all 60 public
  Turbo51 fixture runs, 12 per part across stc12, stc15, stc89, stc15w
  and mcs51.
- The measured files are the unchanged local `Example4.pas`
  (`3daa9f859d00de36b80da6de3c110756192e422fabc75dd27ba7f9eecf4c9c23`)
  and `InlineChar.inc`
  (`c7f47bb54eba54ee0965d35267aa0490bc0bdfe27778a2963c82792a2e8f25dc`).
  They remain in the local Turbo51 example collection. The current-image
  Intel HEX SHA-256 is
  `d3377f3313bb9ffec62a33a23b6390dc77ece868563f72be8a1460aec485ef74`.

From a copy of the example sources, the installed tools produce the link map
and Intel HEX. Count bytes from data records only.

```sh
"$ACKDIR/bin/ack" -mstc12 -O -Rpc-T -c.out -o Example4.out Example4.pas
"$ACKDIR/bin/anm" -n Example4.out > Example4.map
"$ACKDIR/bin/aslod" -r -x -l 61440 -m 0x320 -i 0x80 Example4.out Example4.ihx
```

For the mixed test, call an external `probe` procedure from a Pascal
program and assemble this body as a separate object. Link it with both
the default Pascal startup and `-Rpc-T`.

```asm
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
.define _probe

_probe:
	mov dptr,#1f
	lcall .pushd
	lcall .sig
	lcall .pop16
	mov r6,#6
	mov r7,#0
	lcall .trap
	mov a,#0x52
	lcall .putc
	mov r6,#64
	mov r7,#0
	lcall .push16
	lcall .sim
	mov r6,#6
	mov r7,#0
	lcall .trap
	mov a,#0x4d
	ljmp .putc

1:
	lcall .pop16
	mov a,r6
	add a,#0x30
	lcall .putc
	ret
```

The mask-only case uses the instructions from `mov r6,#64` to
`ljmp .putc`. For the SFR case, use `mov dptr,#0xff80` followed by
`lcall .dpwin`, `mov a,#0x58` and `ljmp .putc`. The experimental
shim exports `.trap` and `.trapu` at the same address with the body
`clr a` followed by `ljmp .exit`.
