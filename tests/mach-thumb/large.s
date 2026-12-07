! Section sizes over 64 KiB (M2): this .text is more than 65536 bytes and
! _big sits past the 64 KiB boundary, so its address only survives if the
! assembler keeps 32-bit section addresses (ADDR_T in mach/thumb/as/mach0.c).
!
! _big returns its own address shifted right by 16: that is 1 for any address
! in 0x10000..0x1ffff, which a truncated 16-bit address would never give.
! The program's exit status is that value, so qemu returning 1 means the
! whole path -- vector table, BL, literal pool, address past 64 KiB -- is
! correct.
!
! Every `ldr rd, =x` has its own `.ltorg` within reach (1020 bytes), which is
! what the code generator does.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define _reset
.define _big
.define _done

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

	.space 65600		! push _big past the 64 KiB boundary

.thumb_func
_big:
	ldr	r0, =_big	! the address of this very function
	lsrs	r0, r0, #16
	bx	lr
	.ltorg
