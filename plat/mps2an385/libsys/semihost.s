!
! ARM semihosting, for plat/mps2an385.
!
! qemu's -semihosting-config enable=on,target=native turns `bkpt 0xab` into a
! host service call.  The calls used here take their arguments differently
! (ARM semihosting spec):
!
!	SYS_WRITE0 (0x04):         r1 = NUL-terminated string
!	SYS_EXIT_EXTENDED (0x20):  r1 = block { reason, status }
!
! SYS_WRITE (0x05) is *not* used: with -semihosting-config target=native qemu
! accepts the call and reports every byte written, but nothing reaches the
! console chardev, whichever of the two documented argument forms is used
! (measured on qemu 11.0.2, see NOTES-MCGG.md).  The console is written one
! character at a time with SYS_WRITE0, which does reach it.
!
! so this routine takes *one* argument, a pointer to
!
!	struct semihost_request { int op; int a; int b; int c; int result; }
!
! and spreads the fields over the registers the call expects.  A single
! pointer argument means the EM calling convention never has to be guessed at
! (it is at [sp] on entry), and the caller is C (libsys/write.c), so the
! compiler builds the request.

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

.define __semihost
__semihost:
	push	{r4, r5}
	ldr	r4, [sp, #8]		! the request (1 argument + 2 saved regs)
	ldr	r0, [r4, #0]		! op

	cmp	r0, #5			! SYS_WRITE: registers, not a block
	bne	1f
	b	3f

1:	cmp	r0, #4			! SYS_WRITE0: the string itself
	bne	2f
	ldr	r1, [r4, #4]
	b	3f

2:	adds	r1, r4, #4		! default: a parameter block { a, b }

3:	bkpt	0xab
	str	r0, [r4, #16]		! result
	pop	{r4, r5}
	bx	lr

! _exit(status) -> does not return.  SYS_EXIT_EXTENDED wants a *static*
! block { reason, status }: with the block on the stack qemu reads the status
! as 0 (measured, qemu 11.0.2), so this one is not built by the C caller.
.define __exit
__exit:
	ldr	r2, =th_exitblk
	ldr	r0, [sp, #0]		! the status
	str	r0, [r2, #4]
	movs	r0, #0x20		! SYS_EXIT_EXTENDED
	mov	r1, r2
	bkpt	0xab
1:	b	1b

th_exitblk:
	.data4 0x20026			! ADP_Stopped_ApplicationExit
	.data4 0
	.ltorg
