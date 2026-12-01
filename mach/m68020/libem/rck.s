.define .rck
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

! Preserve the checked value on the EM stack and remove its descriptor.
! Signed comparisons also handle ranges at both 32-bit integer endpoints.
! ERANGE goes through .trp so ignore masks and returning handlers still work.
.rck:
	move.l (sp)+, a1
	move.l (sp)+, a0
	move.l (sp), d0
	cmp.l (a0), d0
	blt 1f
	cmp.l (4,a0), d0
	ble 2f
1:
	move.l #1, -(sp)
	jsr (.trp)
2:
	jmp (a1)
.align 2
