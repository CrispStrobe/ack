#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Case jumps. Descriptors are in xdata; their jump targets are code
! addresses.

.define .csa, .csb

! Index table: [default][lower bound][upper - lower][targets...].
.csa:
	lcall .popdptr
	mov .t0,DPL		! descriptor
	mov .t1,DPH
	inc dptr
	inc dptr
	lcall .ld16		! lower bound -> R6:R7
	mov a,r6
	mov r2,a
	mov a,r7
	mov r3,a
	lcall .ld16		! range -> R6:R7
	mov .t2,r6
	mov .t3,r7
	lcall .pop16		! index
	clr c
	mov a,r6
	subb a,r2
	mov r6,a
	mov a,r7
	subb a,r3
	mov r7,a		! index - lower (signed)
	jb ACC7,.cdefault
	clr c
	mov a,.t2
	subb a,r6
	mov a,.t3
	subb a,r7
	jc .cdefault		! beyond the range
	mov a,r6		! target at descriptor + 6 + 2 * index
	add a,r6
	mov r6,a
	mov a,r7
	rlc a
	mov r7,a
	mov a,.t0
	add a,#6
	mov DPL,a
	mov a,.t1
	addc a,#0
	mov DPH,a
	mov a,DPL
	add a,r6
	mov DPL,a
	mov a,DPH
	addc a,r7
	mov DPH,a
	lcall .ld16
	mov a,r6
	orl a,r7
	jz .cdefault
	sjmp .cjump

.cdefault:
	mov DPL,.t0
	mov DPH,.t1
	lcall .ld16
	mov a,r6
	orl a,r7
	jnz .cjump
	mov r6,#ECASE
	mov r7,#0
	ljmp .trap
.cjump:
	mov DPL,r6
	mov DPH,r7
	clr a
	jmp @a+dptr

! Search table: [default][count] then count pairs [value][target].
.csb:
	lcall .popdptr
	mov .t0,DPL
	mov .t1,DPH
	lcall .pop16		! value sought
	mov a,r6
	mov r2,a
	mov a,r7
	mov r3,a
	mov DPL,.t0
	mov DPH,.t1
	inc dptr
	inc dptr
	lcall .ld16		! count
	mov .t2,r6
	mov .t3,r7
1:
	mov a,.t2
	orl a,.t3
	jz .cdefault
	lcall .ld16		! value
	mov a,r6
	xrl a,r2
	mov r4,a
	mov a,r7
	xrl a,r3
	orl a,r4
	jnz 2f
	lcall .ld16		! target
	mov a,r6
	orl a,r7
	jz .cdefault
	sjmp .cjump
2:
	inc dptr
	inc dptr
	mov a,.t2
	jnz 3f
	dec .t3
3:
	dec .t2
	sjmp 1b
