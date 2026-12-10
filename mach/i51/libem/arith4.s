#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! 32-bit integer arithmetic. b in .t4...t7, a in R4..R7 (lowest first).

.define .bin4, .adi4, .sbi4, .mli4, .dvu4, .rmu4, .dvi4, .rmi4, .ngi4
.define .sli4, .sri4, .sru4, .neg4567, .bin4r, .bin4s
.define .sli4r, .sri4r, .sru4r, .sl4, .sr4i, .sr4u
.define .adi4r, .sbi4r, .mli4r, .dvu4r, .rmu4r, .dvi4r, .rmi4r
.define .adi4s, .sbi4s, .mli4s, .dvu4s, .rmu4s, .dvi4s, .rmi4s

.bin4:
	lcall .pop32
	mov .t4,r4
	mov .t5,r5
	mov .t6,r6
	mov .t7,r7
	ljmp .pop32

! Register forms (mach/i51/be keeps 4-byte values in registers): those
! ending in r take a in R4..R7 and b in R0..R3, those ending in s a in
! R0..R3 and b in R4..R7; the result in R4..R7.
.bin4s:
	mov .t4,r4
	mov .t5,r5
	mov .t6,r6
	mov .t7,r7
	mov a,r0
	mov r4,a
	mov a,r1
	mov r5,a
	mov a,r2
	mov r6,a
	mov a,r3
	mov r7,a
	ret
.bin4r:
	mov .t4,r0
	mov .t5,r1
	mov .t6,r2
	mov .t7,r3
	ret

.adi4s:
	lcall .bin4s
	sjmp .add32
.adi4r:
	lcall .bin4r
	sjmp .add32
.adi4:
	lcall .bin4
	lcall .add32
	ljmp .push32
.add32:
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
	ret

.sbi4s:
	lcall .bin4s
	sjmp .sub32
.sbi4r:
	lcall .bin4r
	sjmp .sub32
.sbi4:
	lcall .bin4
	lcall .sub32
	ljmp .push32
.sub32:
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
	ret

.mli4s:
	lcall .bin4s
	sjmp .mul32
.mli4r:
	lcall .bin4r
	sjmp .mul32
.mli4:
	lcall .bin4
	lcall .mul32
	ljmp .push32

! a * b, low 32 bits: byte products (MUL AB) added row by row into
! .t8...tb; row i is a_i * b, from .t8+i up, carry in .tc; none for
! a_i = 0.
.mul32:
	clr a
	mov .t8,a
	mov .t9,a
	mov .ta,a
	mov .tb,a
	mov r2,#.t8		! the row's first byte
1:
	mov a,r2
	mov r0,a
	add a,#4-.t8		! a_i is R(4+i)
	mov r1,a
	mov a,@r1
	jz 4f			! a_i = 0: the row adds nothing
	mov r3,a
	mov r1,#.t4
	mov .tc,#0
2:
	mov a,@r1
	mov BREG,r3
	mul ab
	add a,@r0
	mov @r0,a
	mov a,BREG
	addc a,#0
	xch a,.tc
	add a,@r0
	mov @r0,a
	jnc 3f
	inc .tc
3:
	inc r0
	inc r1
	cjne r0,#.tc,2b
4:
	inc r2
	cjne r2,#.tc,1b
	mov r4,.t8
	mov r5,.t9
	mov r6,.ta
	mov r7,.tb
	ret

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
.dvu4s:
	lcall .bin4s
	ljmp .udiv32
.dvu4r:
	lcall .bin4r
	ljmp .udiv32

.rmu4:
	lcall .bin4
	lcall .urem32
	ljmp .push32
.rmu4s:
	lcall .bin4s
	sjmp .urem32
.rmu4r:
	lcall .bin4r
.urem32:
	lcall .udiv32
	mov r4,.t8
	mov r5,.t9
	mov r6,.ta
	mov r7,.tb
	ret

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
	lcall .sdvi32
	ljmp .push32
.dvi4s:
	lcall .bin4s
	sjmp .sdvi32
.dvi4r:
	lcall .bin4r
.sdvi32:
	lcall .sdiv32
	mov c,SIGNA
	jnb SIGNB,1f
	cpl c
1:
	jnc 2f
	ljmp .neg4567
2:
	ret

.rmi4:
	lcall .bin4
	lcall .srem32
	ljmp .push32
.rmi4s:
	lcall .bin4s
	sjmp .srem32
.rmi4r:
	lcall .bin4r
.srem32:
	lcall .sdiv32
	mov r4,.t8
	mov r5,.t9
	mov r6,.ta
	mov r7,.tb
	jnb SIGNA,1f
	ljmp .neg4567
1:
	ret

.ngi4:
	lcall .pop32
	lcall .neg4567
	ljmp .push32

! Shift count (popped first, a word) in R2, capped at 32; then the value.
.shift4:
	lcall .pop16
	mov a,r6
	mov r2,a
	mov a,r7
	mov r3,a
	lcall .cnt4
	ljmp .pop32

! The count R2:R3 -> R2, 33 and above as 32 (unsigned).
.cnt4:
	mov a,r3
	jnz 1f
	mov a,r2
	clr c
	subb a,#33
	jc 2f
1:
	mov r2,#32
2:
	ret

.sli4:
	lcall .shift4
	lcall .sl4
	ljmp .push32
.sri4:
	lcall .shift4
	lcall .sr4i
	ljmp .push32
.sru4:
	lcall .shift4
	lcall .sr4u
	ljmp .push32

! The register forms of mach/i51/be: R4..R7 shifted by R2:R3, in place;
! .sl4, .sr4i and .sr4u take a count up to 32 in R2 and move whole
! bytes before the bit loop (the be moves them itself when the count is
! a constant).
.sli4r:
	lcall .cnt4
.sl4:
	mov a,r2		! whole bytes first
	add a,#0xf8
	jnc 3f
	mov r2,a
	mov a,r4
	mov r4,#0
	xch a,r5
	xch a,r6
	mov r7,a
	sjmp .sl4
3:
	inc r2			! then bits: R2 times (DJNZ)
	sjmp 2f
1:
	mov a,r4		! doubled: ADD needs no CLR C
	add a,r4
	mov r4,a
	mov a,r5
	addc a,r5
	mov r5,a
	mov a,r6
	addc a,r6
	mov r6,a
	mov a,r7
	addc a,r7
	mov r7,a
2:
	djnz r2,1b
	ret

.sri4r:
	lcall .cnt4
.sr4i:
	setb F0
	sjmp .shr4
.sru4r:
	lcall .cnt4
.sr4u:
	clr F0
.shr4:				! F0: signed
	mov a,r7		! F0: the bit shifted in
	mov c,ACC7
	anl c,F0
	mov F0,c
3:
	mov a,r2		! whole bytes first
	add a,#0xf8
	jnc 4f
	mov r2,a
	clr a			! the byte shifted in
	jnb F0,5f
	cpl a
5:
	xch a,r7
	xch a,r6
	xch a,r5
	mov r4,a
	sjmp 3b
4:
	inc r2
	sjmp 2f
1:
	mov a,r7
	mov c,F0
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
2:
	djnz r2,1b
	ret

.define .rol4, .ror4

! Rotate R4..R7 by the popped count (mod 32 via the cap at 32: a full
! rotation leaves the value unchanged).
.rol4:
	lcall .shift4
	inc r2			! R2 times (DJNZ)
	sjmp 2f
1:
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
2:
	djnz r2,1b
	ljmp .push32

.ror4:
	lcall .shift4
	inc r2			! R2 times (DJNZ)
	sjmp 2f
1:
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
2:
	djnz r2,1b
	ljmp .push32
