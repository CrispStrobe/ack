#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! 16-bit integer arithmetic, and logic on n bytes.

.define .bin2, .adi2, .sbi2, .mli2, .dvu2, .rmu2, .dvi2, .rmi2, .ngi2
.define .sli2, .sri2, .sru2, .rol2, .ror2, .udiv16, .mul16
.define .andn, .and2, .and4, .iorn, .ior2, .ior4, .xorn, .xor2, .xor4
.define .comn, .com2, .com4

! Pop b into R2:R3, then a into R6:R7.
.bin2:
	jbc HIN,1f		! HIN: the right operand is in R6:R7
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a
	inc dptr
	sjmp 2f
1:
	mov a,r6
	mov r2,a
	mov a,r7
	mov r3,a
	jbc HIN2,3f		! HIN2: the left operand is in R4:R5
	mov DPL,.spl
	mov DPH,.sph
2:
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
	inc dptr
	mov .spl,DPL
	mov .sph,DPH
	ret
3:
	mov a,r4
	mov r6,a
	mov a,r5
	mov r7,a
	ret

.adi2:
	lcall .bin2
	mov a,r6
	add a,r2
	mov r6,a
	mov a,r7
	addc a,r3
	mov r7,a
	ljmp .push16

.sbi2:
	lcall .bin2
	clr c
	mov a,r6
	subb a,r2
	mov r6,a
	mov a,r7
	subb a,r3
	mov r7,a
	ljmp .push16

.mli2:
	lcall .bin2
	lcall .mul16
	ljmp .push16

! R6:R7 := R6:R7 * R2:R3, low 16 bits. Uses R4, R5.
.mul16:
	mov a,r6
	mov BREG,r2
	mul ab
	mov r4,a
	mov r5,BREG
	mov a,r6
	mov BREG,r3
	mul ab
	add a,r5
	mov r5,a
	mov a,r7
	mov BREG,r2
	mul ab
	add a,r5
	mov r7,a
	mov a,r4
	mov r6,a
	ret

! R6:R7 / R2:R3, unsigned: quotient in R6:R7, remainder in R4:R5.
! Division by zero traps EIDIVZ; if ignored, both are 0.
.udiv16:
	mov a,r2
	orl a,r3
	jnz 1f
	mov r6,#EIDIVZ
	mov r7,#0
	lcall .trap
	mov r4,#0
	mov r5,#0
	mov r6,#0
	mov r7,#0
	ret
1:
	mov r4,#0
	mov r5,#0
	mov a,r3		! a byte by a byte: DIV AB
	orl a,r7
	jnz 5f
	mov a,r6
	mov BREG,r2
	div ab
	mov r6,a
	mov r4,BREG
	ret
5:
	mov r0,#16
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
	mov F0,c		! bit 16 of the remainder
	clr c
	mov a,r4
	subb a,r2
	mov r1,a
	mov a,r5
	subb a,r3
	jnc 3f
	jnb F0,4f
3:
	mov r5,a
	mov a,r1
	mov r4,a
	mov a,r6
	orl a,#1
	mov r6,a
4:
	djnz r0,2b
	ret

.dvu2:
	lcall .bin2
	lcall .udiv16
	ljmp .push16

.rmu2:
	lcall .bin2
	lcall .udiv16
	mov a,r4
	mov r6,a
	mov a,r5
	mov r7,a
	ljmp .push16

! Signed: operate on magnitudes; the quotient is negative when the signs
! differ, the remainder takes the sign of the dividend (C truncation).
.sdiv16:
	mov a,r7
	mov c,ACC7
	mov SIGNA,c
	jnc 1f
	lcall .neg67
1:
	mov a,r3
	mov c,ACC7
	mov SIGNB,c
	jnc 2f
	clr c
	clr a
	subb a,r2
	mov r2,a
	clr a
	subb a,r3
	mov r3,a
2:
	ljmp .udiv16

.neg67:
	clr c
	clr a
	subb a,r6
	mov r6,a
	clr a
	subb a,r7
	mov r7,a
	ret

.dvi2:
	lcall .bin2
	lcall .sdiv16
	mov c,SIGNA
	jnb SIGNB,1f
	cpl c
1:
	jnc 2f
	lcall .neg67
2:
	ljmp .push16

.rmi2:
	lcall .bin2
	lcall .sdiv16
	mov a,r4
	mov r6,a
	mov a,r5
	mov r7,a
	jnb SIGNA,1f
	lcall .neg67
1:
	ljmp .push16

.ngi2:
	lcall .pop16
	lcall .neg67
	ljmp .push16

! Shift count (popped first) in R2, capped at 16; then the value.
.shift2:
	jbc HIN,4f		! HIN: the count is in R6:R7 (.pop16, inline)
	lcall .pop16
4:
	mov a,r7
	jnz 1f
	mov a,r6
	cjne a,#17,2f		! C: below 17
2:
	jc 2f
1:
	mov a,#16
2:
	mov r2,a
	jbc HIN2,3f		! HIN2: the value is in R4:R5
	ljmp .pop16
3:
	mov a,r4
	mov r6,a
	mov a,r5
	mov r7,a
	ret

.sli2:
	lcall .shift2
	inc r2			! R2 times (DJNZ)
	sjmp 2f
1:
	mov a,r6		! doubled: ADD needs no CLR C
	add a,r6
	mov r6,a
	mov a,r7
	rlc a
	mov r7,a
2:
	djnz r2,1b
	jbc HOUT,3f		! HOUT: the result stays in R6:R7 (.push16)
	ljmp .push16
3:
	ret

.sri2:
	lcall .shift2
	inc r2			! R2 times (DJNZ)
	sjmp 2f
1:
	mov a,r7
	mov c,ACC7
	rrc a
	mov r7,a
	mov a,r6
	rrc a
	mov r6,a
2:
	djnz r2,1b
	jbc HOUT,3f		! HOUT: the result stays in R6:R7 (.push16)
	ljmp .push16
3:
	ret

.sru2:
	lcall .shift2
	inc r2			! R2 times (DJNZ)
	sjmp 2f
1:
	clr c
	mov a,r7
	rrc a
	mov r7,a
	mov a,r6
	rrc a
	mov r6,a
2:
	djnz r2,1b
	jbc HOUT,3f		! HOUT: the result stays in R6:R7 (.push16)
	ljmp .push16
3:
	ret

.rol2:
	lcall .shift2
	inc r2			! R2 times (DJNZ)
	sjmp 2f
1:
	mov a,r7
	mov c,ACC7
	mov a,r6
	rlc a
	mov r6,a
	mov a,r7
	rlc a
	mov r7,a
2:
	djnz r2,1b
	ljmp .push16

.ror2:
	lcall .shift2
	inc r2			! R2 times (DJNZ)
	sjmp 2f
1:
	mov a,r6
	rrc a			! bit 0 into C
	mov a,r7
	rrc a
	mov r7,a
	mov a,r6
	rrc a
	mov r6,a
2:
	djnz r2,1b
	ljmp .push16

! Logic on DPTR bytes (at most 255): a op b, with b on top.
.and2:
	mov dptr,#2
	sjmp .andn
.and4:
	mov dptr,#4
.andn:
	mov r3,#0
	sjmp .logic
.ior2:
	mov dptr,#2
	sjmp .iorn
.ior4:
	mov dptr,#4
.iorn:
	mov r3,#1
	sjmp .logic
.xor2:
	mov dptr,#2
	sjmp .xorn
.xor4:
	mov dptr,#4
.xorn:
	mov r3,#2
.logic:
	mov r2,DPL
	mov .t0,.spl		! b
	mov .t1,.sph
	mov a,.spl
	add a,r2
	mov .t2,a		! a, and the result
	mov a,.sph
	addc a,#0
	mov .t3,a
	mov .spl,.t2
	mov .sph,.t3
1:
	mov a,r2
	jz 5f
	mov DPL,.t0
	mov DPH,.t1
	movx a,@dptr
	mov BREG,a
	inc dptr
	mov .t0,DPL
	mov .t1,DPH
	mov DPL,.t2
	mov DPH,.t3
	movx a,@dptr
	cjne r3,#0,2f
	anl a,BREG
	sjmp 4f
2:
	cjne r3,#1,3f
	orl a,BREG
	sjmp 4f
3:
	xrl a,BREG
4:
	movx @dptr,a
	inc dptr
	mov .t2,DPL
	mov .t3,DPH
	dec r2
	sjmp 1b
5:
	ret

.com2:
	mov dptr,#2
	sjmp .comn
.com4:
	mov dptr,#4
.comn:
	mov r2,DPL
	mov DPL,.spl
	mov DPH,.sph
	inc r2			! R2 times (DJNZ)
	sjmp 2f
1:
	movx a,@dptr
	cpl a
	movx @dptr,a
	inc dptr
2:
	djnz r2,1b
	ret
