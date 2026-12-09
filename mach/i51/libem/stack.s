#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! The EM stack (xdata) and memory access. DPTR is left just past the
! bytes read or written, except by the pushes of a word (.push16,
! .pushd, .push45, .pushab): there it is at the high byte.

.define .pushd, .push16, .pop16, .popdptr, .push32, .pop32, .pop45, .push45
.define .ld16, .st16, .ld32, .st32, .lbadd, .pushab, .popab, .dptrwin, .dpwin
.define .ld32b, .st32b, .push32b, .pop32b

! Push DPTR.
.pushd:
	mov r6,DPL
	mov r7,DPH
! Push R6:R7. With HOUT set (by the code generator, before a routine
! whose last act is this push), the value stays in R6:R7 instead: the
! held top of stack of mach/i51/be (I51-PLAN M3.9).
.push16:
	jbc HOUT,9f
	mov a,.spl
	add a,#0xfe		! SP - 2; C clear means a borrow
	mov .spl,a
	mov DPL,a
	jc 8f
	dec .sph
8:
	mov DPH,.sph
	mov a,r6
	movx @dptr,a
	inc dptr
	mov a,r7
	movx @dptr,a		! (DPTR at the high byte, as .push45 leaves it)
	ret
9:
	ret

! Pop into R6:R7. (.ld16 and .st16 are inlined in the hot paths: M3.9.)
.pop16:
	jbc HIN,9f		! HIN: the item is already in R6:R7
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
	inc dptr
	mov .spl,DPL
	mov .sph,DPH
	ret
9:
	ret

! Push R4:R5 (the second held item, mach/i51/be: M3.9), R6:R7 untouched.
.push45:
	mov a,.spl
	add a,#0xfe
	mov .spl,a
	mov DPL,a
	jc 8f
	dec .sph
8:
	mov DPH,.sph
	mov a,r4
	movx @dptr,a
	inc dptr
	mov a,r5
	movx @dptr,a
	ret

! Pop into R4:R5, R6:R7 untouched: the second register argument
! (mach/i51/be, I51-PLAN M3.9).
.pop45:
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	mov r4,a
	inc dptr
	movx a,@dptr
	mov r5,a
	inc dptr
	mov .spl,DPL
	mov .sph,DPH
	ret

! Pop into DPTR.
.popdptr:
	lcall .pop16
	mov DPL,r6
	mov DPH,r7
	ret

! Push R4..R7 (R4 lowest).
.push32:
	clr c
	mov a,.spl
	subb a,#4
	mov .spl,a
	mov DPL,a
	mov a,.sph
	subb a,#0
	mov .sph,a
	mov DPH,a
	ljmp .st32

! Pop into R4..R7.
.pop32:
	mov DPL,.spl
	mov DPH,.sph
	lcall .ld32
	mov .spl,DPL
	mov .sph,DPH
	ret

! Push and pop R0..R3 (R0 lowest), for mach/i51/be.
.push32b:
	clr c
	mov a,.spl
	subb a,#4
	mov .spl,a
	mov DPL,a
	mov a,.sph
	subb a,#0
	mov .sph,a
	mov DPH,a
	ljmp .st32b
.pop32b:
	mov DPL,.spl
	mov DPH,.sph
	lcall .ld32b
	mov .spl,DPL
	mov .sph,DPH
	ret

.ld16:
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
	inc dptr
	ret

.st16:
	mov a,r6
	movx @dptr,a
	inc dptr
	mov a,r7
	movx @dptr,a
	inc dptr
	ret

.ld32:
	movx a,@dptr
	mov r4,a
	inc dptr
	movx a,@dptr
	mov r5,a
	inc dptr
	sjmp .ld16

.st32:
	mov a,r4
	movx @dptr,a
	inc dptr
	mov a,r5
	movx @dptr,a
	inc dptr
	sjmp .st16

! The same with R0..R3 (R0 lowest).
.ld32b:
	movx a,@dptr
	mov r0,a
	inc dptr
	movx a,@dptr
	mov r1,a
	inc dptr
	movx a,@dptr
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a
	inc dptr
	ret

.st32b:
	mov a,r0
	movx @dptr,a
	inc dptr
	mov a,r1
	movx @dptr,a
	inc dptr
	mov a,r2
	movx @dptr,a
	inc dptr
	mov a,r3
	movx @dptr,a
	inc dptr
	ret

! DPTR += LB.
.lbadd:
	mov a,DPL
	add a,.lbl
	mov DPL,a
	mov a,DPH
	addc a,.lbh
	mov DPH,a
	ret

! Push A (low byte) and B (high byte); R0..R7 untouched. For the second
! code path of mach/i51/be (doc/I51-REGALLOC.md).
.pushab:
	push ACC
	mov a,.spl
	add a,#0xfe
	mov .spl,a
	mov DPL,a
	jc 1f
	dec .sph
1:
	mov DPH,.sph
	pop ACC
	movx @dptr,a
	inc dptr
	mov a,BREG
	movx @dptr,a
	ret

! Pop into A (low byte) and B (high byte); R0..R7 untouched.
.popab:
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	push ACC
	inc dptr
	movx a,@dptr
	mov BREG,a
	inc dptr
	mov .spl,DPL
	mov .sph,DPH
	pop ACC
	ret

! DPTR (DPH = 0xFF) in the SFR window? SFRs are not indirectly
! addressable (mach/i51/README, section 7): trap EMEMFLT. DPTR is kept.
! .dpwin tests DPH first (be calls it before an access through a
! pointer); .dptrwin is reached with DPH = 0xFF. With the code window
! (be -c, cwin.s) be calls .dptrwin for any DPTR from 0x8000 on, before
! a store, and nothing there is writable: trap.
.dpwin:
	mov a,DPH
	cjne a,#0xff,1f
.dptrwin:
#ifndef __I51_CODEWIN
	mov a,DPL
	jnb ACC7,1f
#endif
	push DPL
	push DPH
	mov r6,#21		! EMEMFLT
	mov r7,#0
	lcall .trapu
	pop DPH
	pop DPL
1:
	ret
