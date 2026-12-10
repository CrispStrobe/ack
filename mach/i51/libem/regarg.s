#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Register arguments of exported procedures (I51-PLAN M3.24, mach/i51/README
! section 4). A direct call that drops 2, 4 or 6 argument bytes or more
! passes them in R6:R7 (the first argument, the bytes at the EM SP), R4:R5
! (the next two bytes) and R2:R3 (the two after) and calls .R2_<name>,
! .R4_<name> or .R6_<name>; every procedure keeps its EM entry _<name>,
! which pointers and assembly call with the arguments on the EM stack.

.define .rfrm2, .rfrm4, .rfrm6, .xarg2, .xarg4, .xarg6

! The register entry of a procedure whose body wants its arguments on the
! EM stack: ".R4_f: lcall .rfrm4" right before "_f:". It pushes R6:R7 at the
! new EM SP and R4:R5 above it, as the caller would have, calls the code
! after the LCALL (_f), drops the arguments when that returns, and returns
! to the caller of .R4_f. The result stays in .fra.
.rfrm4:
	mov a,r4
	mov BREG,r5
	lcall .pushab
	lcall .push16		! (HOUT is clear at a call)
	pop DPH			! _f
	pop DPL
	lcall 1f
	ljmp .asp4
1:
	clr a
	jmp @a+dptr

.rfrm6:
	mov a,r2
	mov BREG,r3
	lcall .pushab
	mov a,r4
	mov BREG,r5
	lcall .pushab
	lcall .push16
	pop DPH
	pop DPL
	lcall 1f
	ljmp .asp6
1:
	clr a
	jmp @a+dptr

.rfrm2:
	lcall .push16
	pop DPH
	pop DPL
	lcall 1f
	ljmp .asp2
1:
	clr a
	jmp @a+dptr

! The register entry of a static variant whose arguments live in its xdata
! block: R6:R7, R4:R5 and R2:R3 to DPTR.
.xarg6:
	lcall .xarg4
	inc dptr
	mov a,r2
	movx @dptr,a
	inc dptr
	mov a,r3
	movx @dptr,a
	ret

.xarg4:
	mov a,r6
	movx @dptr,a
	inc dptr
	mov a,r7
	movx @dptr,a
	inc dptr
	mov a,r4
	movx @dptr,a
	inc dptr
	mov a,r5
	movx @dptr,a
	ret

.xarg2:
	mov a,r6
	movx @dptr,a
	inc dptr
	mov a,r7
	movx @dptr,a
	ret
