!
! The console and the exit call, for plat/mps2-an385: ARM semihosting.
!
! qemu's -semihosting-config enable=on,target=native turns `bkpt 0xab` into a
! host service call.  r0 is the request; for SYS_WRITE (0x05) r1 is the
! handle (1 = stdout, 2 = stderr), r2 the buffer and r3 the length, and the
! call returns the number of bytes *not* written.
!
! EM calling convention: the caller pushes the arguments (so the last one is
! on top), the callee leaves them and pushes its result on top of them.  The
! caller then adjusts the stack pointer by all but one word and loads the
! result.  These routines are leaf functions with no frame, so sp+0 is the
! last argument on entry.

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

! _write(fd, buffer, count) -> count written
.define _write
_write:
	ldr	r3, [sp, #0]		! count
	ldr	r1, [sp, #8]		! fd
	cmp	r1, #2
	bls	1f
	movs	r1, #2			! unknown fd: use the debug console
1:
	movs	r0, #0x05		! SYS_WRITE
	ldr	r2, [sp, #4]		! buffer
	bkpt	0xab			! r0 = bytes not written
	ldr	r1, [sp, #0]		! count again
	subs	r0, r1, r0		! bytes written
	sub	sp, #4
	str	r0, [sp]
	bx	lr

! _read(fd, buffer, count) -> 0: no input device on the test platform
.define _read
_read:
	movs	r0, #0
	sub	sp, #4
	str	r0, [sp]
	bx	lr

! _exit(status) -> does not return
.define _exit
_exit:
	ldr	r2, =blk02
	ldr	r0, [sp, #0]		! the status
	str	r0, [r2, #4]
	movs	r0, #0x20		! SYS_EXIT_EXTENDED
	mov	r1, r2
	bkpt	0xab
1:	b	1b

blk02:
	.data4 0x20026			! ADP_Stopped_ApplicationExit
	.data4 0
	.ltorg
