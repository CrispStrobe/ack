#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define __pc_rndrem, .R4__pc_rndrem

! libpc's Turbo51 Random(n) checks that the divisor is positive. Its
! generator yields values from 0 to 32767. Take the divisor first so a
! call can leave the generated value in the second register pair.
__pc_rndrem:
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a
	inc dptr
	lcall .ld16
	ljmp .pc_rndrem
.R4__pc_rndrem:
	mov a,r6
	mov r2,a
	mov a,r7
	mov r3,a
	mov a,r4
	mov r6,a
	mov a,r5
	mov r7,a
.pc_rndrem:
	lcall .rndrem15
	mov .fra,r4
	mov .fra+1,r5
	ret

! R6:R7 contains the 15-bit dividend. R2:R3 contains the positive
! divisor. Return the remainder in R4:R5.
.rndrem15:
	mov r4,#0
	mov r5,#0
	mov a,r3
	orl a,r7
	jnz 1f
	mov a,r6
	mov BREG,r2
	div ab
	mov r4,BREG
	ret
1:
	! Skip the dividend's leading zero bit.
	clr c
	mov a,r6
	rlc a
	mov r6,a
	mov a,r7
	rlc a
	mov r7,a
	mov r0,#15
2:
	clr c
	mov a,r6
	rlc a
	mov r6,a
	mov a,r7
	rlc a
	mov r7,a
	mov a,r4
	rlc a
	mov r4,a
	mov a,r5
	rlc a
	mov r5,a
	! The old remainder is below the positive signed divisor, so
	! doubling it and adding the next bit fits in an unsigned word.
	clr c
	mov a,r4
	subb a,r2
	mov r1,a
	mov a,r5
	subb a,r3
	jc 3f
	mov r5,a
	mov a,r1
	mov r4,a
3:
	djnz r0,2b
	ret
