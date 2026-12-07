! Two-module link test, module A: the calls and relocations.
!
!   _main calls _f in module B (BL across modules; RELOTHUMBBL)
!   _main loads the address of _g in module B's .data through a literal
!   pool word (RELO4 in .text), reads it and returns 30 + _g = 42.
!
! The image is a standalone Cortex-M program: word 0 is the initial SP and
! word 1 the reset vector, as qemu-system-arm -M mps2-an385 wants.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define reset
.define exit_with_r0
.extern _f
.extern _g

.sect .text
	.data4 0x00400000	! initial SP
	.data4 reset+1		! reset vector, Thumb bit set

reset:
	bl	_main
	bl	exit_with_r0

_main:
	push	{lr}
	bl	_f
	ldr	r1, =_g
	ldr	r1, [r1]
	adds	r0, r0, r1
	pop	{pc}

exit_with_r0:
	mov	r2, r0
	movs	r0, #0x20		! SYS_EXIT_EXTENDED
	ldr	r1, =blk
	str	r2, [r1, #4]
	bkpt	0xab

blk:
	.data4 0x20026			! ADP_Stopped_ApplicationExit
	.data4 0

	.ltorg
