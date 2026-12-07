! Literal pools: two .ltorg regions in one section, so that the second pool
! is only correct if the pool addresses are tracked per pass and per pool.
!
! `ldr rd, =value` is a pc-relative load of a word that the assembler places
! at the next `.ltorg`.  The values are chosen so that a wrong pool address
! produces a different instruction word.

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

first:
	ldr	r0, =0x12345678
	ldr	r1, =0x00000123
	.ltorg
	movs	r2, #1
	ldr	r3, =0xdeadbeef
	ldr	r4, =0x0000beef
	bx	lr
	.ltorg
