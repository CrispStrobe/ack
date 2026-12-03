#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Case jumps. Descriptors are in xdata, or in the code window; their
! jump targets are code addresses.

.define .csa, .csb, .ccase

! The jump of both (a routine of its own, so that a program with only
! one kind of case table links only that one): to the target R6:R7, or
! to the default of the descriptor at .t0:.t1 when it is 0; with no
! default either, the trap ECASE.
.ccase:
	mov a,r6
	orl a,r7
	jnz .cjump
.cdefault:
	mov DPL,.t0
	mov DPH,.t1
#ifdef __I51_CODEWIN
	lcall .ldp16	! may be in the code window
#else
	lcall .ld16	! may be in the code window
#endif
	mov a,r6
	orl a,r7
	jnz .cjump
	mov r6,#ECASE
	mov r7,#0
	ljmp .trapu
.cjump:
	mov DPL,r6
	mov DPH,r7
	clr a
	jmp @a+dptr

! Index table: [default][lower bound][upper - lower][targets...].
.csa:
	lcall .popdptr
	mov .t0,DPL		! descriptor
	mov .t1,DPH
	inc dptr
	inc dptr
#ifdef __I51_CODEWIN
	lcall .ldp16		! lower bound -> R6:R7
#else
	lcall .ld16		! lower bound -> R6:R7
#endif
	mov a,r6
	mov r2,a
	mov a,r7
	mov r3,a
#ifdef __I51_CODEWIN
	lcall .ldp16		! range -> R6:R7
#else
	lcall .ld16		! range -> R6:R7
#endif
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
	jb ACC7,1f
	clr c
	mov a,.t2
	subb a,r6
	mov a,.t3
	subb a,r7
	jc 1f			! beyond the range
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
#ifdef __I51_CODEWIN
	lcall .ldp16	! may be in the code window
#else
	lcall .ld16	! may be in the code window
#endif
	ljmp .ccase
1:
	ljmp .cdefault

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
#ifdef __I51_CODEWIN
	lcall .ldp16		! count
#else
	lcall .ld16		! count
#endif
	mov .t2,r6
	mov .t3,r7
1:
	mov a,.t2
	orl a,.t3
	jz 4f
#ifdef __I51_CODEWIN
	lcall .ldp16		! value
#else
	lcall .ld16		! value
#endif
	mov a,r6
	xrl a,r2
	mov r4,a
	mov a,r7
	xrl a,r3
	orl a,r4
	jnz 2f
#ifdef __I51_CODEWIN
	lcall .ldp16		! target
#else
	lcall .ld16		! target
#endif
	ljmp .ccase
2:
	inc dptr
	inc dptr
	mov a,.t2
	jnz 3f
	dec .t3
3:
	dec .t2
	sjmp 1b
4:
	ljmp .cdefault
