! Vector table and semihosting exit wrapper for qemu-system-arm -M mps2-an385.
!
! The initial stack pointer is the top of the machine's 4 MB SSRAM and the
! reset vector is reset|1 (Thumb state).  exit_with_r0 ends the emulator with
! the value of r0 as the host exit status through SYS_EXIT_EXTENDED.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define reset
.define exit_with_r0
.extern _main

.sect .text
	.data4 0x00400000		! initial SP
	.data4 reset+1			! reset vector, Thumb bit set

reset:
	bl	_main
	bl	exit_with_r0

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
