#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! 32-bit integer arithmetic. b in .t4...t7, a in R4..R7 (lowest first).

.define .bin4, .adi4, .sbi4, .mli4, .dvu4, .rmu4, .dvi4, .rmi4, .ngi4
.define .sli4, .sri4, .sru4, .neg4567

.bin4:
	lcall .pop32
	mov .t4,r4
	mov .t5,r5
	mov .t6,r6
	mov .t7,r7
	ljmp .pop32

.adi4:
	lcall .bin4
	mov a,r4
	add a,.t4
	mov r4,a
	mov a,r5
	addc a,.t5
	mov r5,a
	mov a,r6
	addc a,.t6
	mov r6,a
	mov a,r7
	addc a,.t7
	mov r7,a
	ljmp .push32

.sbi4:
	lcall .bin4
	clr c
	mov a,r4
	subb a,.t4
	mov r4,a
	mov a,r5
	subb a,.t5
	mov r5,a
	mov a,r6
	subb a,.t6
	mov r6,a
	mov a,r7
	subb a,.t7
	mov r7,a
	ljmp .push32

! a * b, low 32 bits: shift and add into .t8...tb.
.mli4:
	lcall .bin4
	mov .t8,#0
	mov .t9,#0
	mov .ta,#0
	mov .tb,#0
	mov r0,#32
1:
	mov a,.t7		! b >>= 1, low bit into C
	clr c
	rrc a
	mov .t7,a
	mov a,.t6
	rrc a
	mov .t6,a
	mov a,.t5
	rrc a
	mov .t5,a
	mov a,.t4
	rrc a
	mov .t4,a
	jnc 2f
	mov a,.t8
	add a,r4
	mov .t8,a
	mov a,.t9
	addc a,r5
	mov .t9,a
	mov a,.ta
	addc a,r6
	mov .ta,a
	mov a,.tb
	addc a,r7
	mov .tb,a
2:
	clr c			! a <<= 1
	mov a,r4
	rlc a
	mov r4,a
	mov a,r5
	rlc a
	mov r5,a
	mov a,r6
	rlc a
	mov r6,a
	mov a,r7
	rlc a
	mov r7,a
	djnz r0,1b
	mov r4,.t8
	mov r5,.t9
	mov r6,.ta
	mov r7,.tb
	ljmp .push32

! R4..R7 / .t4...t7, unsigned: quotient in R4..R7, remainder in .t8...tb.
.udiv32:
	mov a,.t4
	orl a,.t5
	orl a,.t6
	orl a,.t7
	jnz 1f
	mov r6,#EIDIVZ
	mov r7,#0
	lcall .trap
	clr a
	mov r4,a
	mov r5,a
	mov r6,a
	mov r7,a
	mov .t8,a
	mov .t9,a
	mov .ta,a
	mov .tb,a
	ret
1:
	mov .t8,#0
	mov .t9,#0
	mov .ta,#0
	mov .tb,#0
	mov r0,#32
2:
	clr c
	mov a,r4
	rlc a
	mov r4,a
	mov a,r5
	rlc a
	mov r5,a
	mov a,r6
	rlc a
	mov r6,a
	mov a,r7
	rlc a
	mov r7,a
	mov a,.t8
	rlc a
	mov .t8,a
	mov a,.t9
	rlc a
	mov .t9,a
	mov a,.ta
	rlc a
	mov .ta,a
	mov a,.tb
	rlc a
	mov .tb,a
	mov F0,c		! bit 32 of the remainder
	clr c
	mov a,.t8
	subb a,.t4
	mov .tc,a
	mov a,.t9
	subb a,.t5
	mov .td,a
	mov a,.ta
	subb a,.t6
	mov .te,a
	mov a,.tb
	subb a,.t7
	jnc 3f
	jnb F0,4f
3:
	mov .tb,a
	mov .ta,.te
	mov .t9,.td
	mov .t8,.tc
	mov a,r4
	orl a,#1
	mov r4,a
4:
	djnz r0,2b
	ret

.dvu4:
	lcall .bin4
	lcall .udiv32
	ljmp .push32

.rmu4:
	lcall .bin4
	lcall .udiv32
	mov r4,.t8
	mov r5,.t9
	mov r6,.ta
	mov r7,.tb
	ljmp .push32

.neg4567:
	clr c
	clr a
	subb a,r4
	mov r4,a
	clr a
	subb a,r5
	mov r5,a
	clr a
	subb a,r6
	mov r6,a
	clr a
	subb a,r7
	mov r7,a
	ret

.sdiv32:
	mov a,r7
	mov c,ACC7
	mov SIGNA,c
	jnc 1f
	lcall .neg4567
1:
	mov a,.t7
	mov c,ACC7
	mov SIGNB,c
	jnc 2f
	clr c
	clr a
	subb a,.t4
	mov .t4,a
	clr a
	subb a,.t5
	mov .t5,a
	clr a
	subb a,.t6
	mov .t6,a
	clr a
	subb a,.t7
	mov .t7,a
2:
	ljmp .udiv32

.dvi4:
	lcall .bin4
	lcall .sdiv32
	mov c,SIGNA
	jnb SIGNB,1f
	cpl c
1:
	jnc 2f
	lcall .neg4567
2:
	ljmp .push32

.rmi4:
	lcall .bin4
	lcall .sdiv32
	mov r4,.t8
	mov r5,.t9
	mov r6,.ta
	mov r7,.tb
	jnb SIGNA,1f
	lcall .neg4567
1:
	ljmp .push32

.ngi4:
	lcall .pop32
	lcall .neg4567
	ljmp .push32

! Shift count (popped first, a word) in R2, capped at 32; then the value.
.shift4:
	lcall .pop16
	mov a,r7
	jnz 1f
	mov a,r6
	clr c
	subb a,#33
	jc 2f
1:
	mov r6,#32
2:
	mov a,r6
	mov r2,a
	ljmp .pop32

.sli4:
	lcall .shift4
1:
	mov a,r2
	jz 2f
	clr c
	mov a,r4
	rlc a
	mov r4,a
	mov a,r5
	rlc a
	mov r5,a
	mov a,r6
	rlc a
	mov r6,a
	mov a,r7
	rlc a
	mov r7,a
	dec r2
	sjmp 1b
2:
	ljmp .push32

.sri4:
	lcall .shift4
	mov r3,#1
	sjmp .shr4
.sru4:
	lcall .shift4
	mov r3,#0
.shr4:
	mov a,r2
	jz 2f
	mov a,r7
	cjne r3,#1,1f		! CJNE sets C: choose the incoming bit after it
	mov c,ACC7
	sjmp 3f
1:
	clr c
3:
	rrc a
	mov r7,a
	mov a,r6
	rrc a
	mov r6,a
	mov a,r5
	rrc a
	mov r5,a
	mov a,r4
	rrc a
	mov r4,a
	dec r2
	sjmp .shr4
2:
	ljmp .push32

.define .rol4, .ror4

! Rotate R4..R7 by the popped count (mod 32 via the cap at 32: a full
! rotation leaves the value unchanged).
.rol4:
	lcall .shift4
1:
	mov a,r2
	jz 2f
	mov a,r7
	mov c,ACC7
	mov a,r4
	rlc a
	mov r4,a
	mov a,r5
	rlc a
	mov r5,a
	mov a,r6
	rlc a
	mov r6,a
	mov a,r7
	rlc a
	mov r7,a
	dec r2
	sjmp 1b
2:
	ljmp .push32

.ror4:
	lcall .shift4
1:
	mov a,r2
	jz 2f
	mov a,r4
	rrc a			! bit 0 into C
	mov a,r7
	rrc a
	mov r7,a
	mov a,r6
	rrc a
	mov r6,a
	mov a,r5
	rrc a
	mov r5,a
	mov a,r4
	rrc a
	mov r4,a
	dec r2
	sjmp 1b
2:
	ljmp .push32
