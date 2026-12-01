#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Block compare, sets, arrays and range checks. Array descriptors and
! range bounds may be `rom` data in the code window (cwin.s).

.define .cmsn, .cms2, .cms4, .innn, .inn2, .inn4, .setn, .set2, .set4
.define .lar, .sar, .aar, .rck

EARRAY = 0
ERANGE = 1
ESET = 2

.cms2:
	mov dptr,#2
	sjmp .cmsn
.cms4:
	mov dptr,#4
! Pop two groups of DPTR bytes (at most 255); push 0 if equal, else 1.
.cmsn:
	mov r2,DPL
	mov r3,#0		! result
	mov .t0,.spl		! one group
	mov .t1,.sph
	mov a,.spl
	add a,r2
	mov .t2,a		! the other
	mov a,.sph
	addc a,#0
	mov .t3,a
	mov a,.t2		! SP += 2n
	add a,r2
	mov .spl,a
	mov a,.t3
	addc a,#0
	mov .sph,a
1:
	mov a,r2
	jz 2f
	mov DPL,.t0
	mov DPH,.t1
	movx a,@dptr
	inc dptr
	mov .t0,DPL
	mov .t1,DPH
	mov BREG,a
	mov DPL,.t2
	mov DPH,.t3
	movx a,@dptr
	inc dptr
	mov .t2,DPL
	mov .t3,DPH
	xrl a,BREG
	jz 3f
	mov r3,#1
3:
	dec r2
	sjmp 1b
2:
	mov a,r3
	mov r6,a
	mov r7,#0
	ljmp .push16

! Bit number R6:R7 -> DPTR := SP + (bit >> 3), A := mask. C set if the
! bit is outside a set of R2 bytes. Uses R4, R5.
.bitaddr:
	mov a,r6
	anl a,#7
	mov r4,a
	inc r4
	mov a,#1
	sjmp 2f
1:
	rl a
2:
	djnz r4,1b
	mov r5,a		! mask = 1 << (bit & 7)
	mov r4,#3
3:
	clr c			! R6:R7 >>= 1, three times
	mov a,r7
	rrc a
	mov r7,a
	mov a,r6
	rrc a
	mov r6,a
	djnz r4,3b
	mov a,r7
	jnz 4f
	clr c
	mov a,r6
	subb a,r2
	jnc 4f
	mov a,.spl
	add a,r6
	mov DPL,a
	mov a,.sph
	addc a,#0
	mov DPH,a
	mov a,r5
	clr c
	ret
4:
	setb c
	ret

.inn2:
	mov dptr,#2
	sjmp .innn
.inn4:
	mov dptr,#4
! Pop a bit number; then test it in the set of DPTR bytes on top and
! replace the set by 0 or 1.
.innn:
	mov r2,DPL
	lcall .pop16
	lcall .bitaddr
	mov r3,#0
	jc 1f
	mov r5,a
	movx a,@dptr
	anl a,r5
	jz 1f
	mov r3,#1
1:
	mov a,.spl
	add a,r2
	mov .spl,a
	mov a,.sph
	addc a,#0
	mov .sph,a
	mov a,r3
	mov r6,a
	mov r7,#0
	ljmp .push16

.set2:
	mov dptr,#2
	sjmp .setn
.set4:
	mov dptr,#4
! Pop a bit number; push a set of DPTR bytes with only that bit.
.setn:
	mov r2,DPL
	lcall .pop16
	mov .t4,r6
	mov .t5,r7
	mov .t6,r2
	mov a,r2
	mov DPL,a
	mov DPH,#0
	lcall .zern		! (counts R2 down)
	mov r2,.t6
	mov r6,.t4
	mov r7,.t5
	lcall .bitaddr
	jc 1f
	mov r5,a
	movx a,@dptr
	orl a,r5
	movx @dptr,a
	ret
1:
	mov r6,#ESET
	mov r7,#0
	ljmp .trap

! Arrays: pop descriptor (lower bound, upper - lower, element size),
! pop index, pop base. .t4:.t5 := element address, R2:R3 := size.
.aelem:
	lcall .popdptr
#ifdef __I51_CODEWIN
	lcall .ldp16		! lower bound
#else
	lcall .ld16		! lower bound
#endif
	mov .t0,r6
	mov .t1,r7
#ifdef __I51_CODEWIN
	lcall .ldp16		! range
#else
	lcall .ld16		! range
#endif
	mov .t2,r6
	mov .t3,r7
#ifdef __I51_CODEWIN
	lcall .ldp16		! element size
#else
	lcall .ld16		! element size
#endif
	mov .t6,r6
	mov .t7,r7
	lcall .pop16		! index
	clr c
	mov a,r6
	subb a,.t0
	mov r6,a
	mov a,r7
	subb a,.t1
	mov r7,a
	jb ACC7,1f
	clr c
	mov a,.t2
	subb a,r6
	mov a,.t3
	subb a,r7
	jnc 2f
1:
	mov .t4,r6
	mov .t5,r7
	mov r6,#EARRAY
	mov r7,#0
	lcall .trap
	mov r6,.t4
	mov r7,.t5
2:
	mov r2,.t6
	mov r3,.t7
	lcall .mul16		! offset
	mov .t4,r6
	mov .t5,r7
	lcall .pop16		! base
	mov a,r6
	add a,.t4
	mov .t4,a
	mov a,r7
	addc a,.t5
	mov .t5,a
	mov r2,.t6
	mov r3,.t7
	ret

.aar:
	lcall .aelem
	mov DPL,.t4
	mov DPH,.t5
	ljmp .pushd
.lar:
	lcall .aelem
	mov DPL,.t4
	mov DPH,.t5
	lcall .pushd
	mov DPL,r2
	mov DPH,r3
	ljmp .loin
.sar:
	lcall .aelem
	mov DPL,.t4
	mov DPH,.t5
	lcall .pushd
	mov DPL,r2
	mov DPH,r3
	ljmp .stin

! Pop a descriptor (lower, upper); trap ERANGE if the word on top is
! outside it. The word stays.
.rck:
	lcall .popdptr
#ifdef __I51_CODEWIN
	lcall .ldp16	! may be in the code window
#else
	lcall .ld16
#endif
	mov a,r6
	mov r2,a
	mov a,r7
	mov r3,a
#ifdef __I51_CODEWIN
	lcall .ldp16	! may be in the code window
#else
	lcall .ld16
#endif
	mov .t0,r6
	mov .t1,r7
	mov DPL,.spl
	mov DPH,.sph
	lcall .ld16		! the value
	mov a,r7		! value < lower ?
	xrl a,r3
	jnb ACC7,1f
	mov a,r7
	jb ACC7,3f
	sjmp 2f
1:
	clr c
	mov a,r6
	subb a,r2
	mov a,r7
	subb a,r3
	jc 3f
2:
	mov a,r7		! value > upper ?
	xrl a,.t1
	jnb ACC7,4f
	mov a,r7
	jnb ACC7,3f
	ret
4:
	clr c
	mov a,.t0
	subb a,r6
	mov a,.t1
	subb a,r7
	jc 3f
	ret
3:
	mov r6,#ERANGE
	mov r7,#0
	ljmp .trap
