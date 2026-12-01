! Darwin BSD syscall 10, bsd/kern/syscalls.master in Apple's XNU sources.
.sect .text
.define _unlink
_unlink:
	addi r0, r0, 10
	lwz r3, 0(sp)
	sc 0
	b .set_errno
	bclr 20, 0, 0
