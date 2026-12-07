! Section sizes over 64 KiB (M2), module A: the vector table, the call into
! the module whose .text is over 64 KiB, and the semihosting exit.
!
! Exit status is _big's return value (42) if everything works: the BL crosses
! into module B at an address past the 64 KiB boundary.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define _reset
.define _done
.extern _big

.sect .text
	.data4 0x00400000	! initial SP
	.data4 _reset		! reset vector

.thumb_func
_reset:
	bl	_big
	bl	_done

.thumb_func
_done:
	mov	r2, r0
	movs	r0, #0x20	! SYS_EXIT_EXTENDED
	ldr	r1, =blk
	str	r2, [r1, #4]
	bkpt	0xab
blk:
	.data4 0x20026		! ADP_Stopped_ApplicationExit
	.data4 0
	.ltorg
