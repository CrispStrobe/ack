! Thumb bit test, module A: the vector table, main, and the exit wrapper.
!
!   word 1 of the vector table holds the address of _reset (module B) taken
!   as data; qemu enters Thumb state only if that address has bit 0 set,
!   otherwise the core locks up.
!   _main loads the address of _f (also module B) from a literal pool word
!   and calls it with blx, which faults on an even address too.
!
! `.thumb_func` marks the next label as a Thumb function, as in GNU as: its
! symbol value then has bit 0 set (the Thumb state bit), so every address
! taken as data carries it.  Branches mask it off again.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define _main
.define exit_with_r0
.extern _reset
.extern _f

.sect .text
	.data4 0x00400000	! initial SP
	.data4 _reset		! reset vector; the Thumb bit comes from the symbol

.thumb_func
_main:
	push	{lr}
	ldr	r0, =_f
	blx	r0
	pop	{pc}

.thumb_func
exit_with_r0:
	mov	r2, r0
	movs	r0, #0x20	! SYS_EXIT_EXTENDED
	ldr	r1, =blk
	str	r2, [r1, #4]
	bkpt	0xab

blk:
	.data4 0x20026		! ADP_Stopped_ApplicationExit
	.data4 0
	.ltorg
