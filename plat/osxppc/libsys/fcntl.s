! Apple XNU xnu-792 bsd/kern/syscalls.master: fcntl is syscall 92.
.sect .text
.define _fcntl
_fcntl:
	addi r0, r0, 92
	lwz r3, 0(sp)
	lwz r4, 4(sp)
	lwz r5, 8(sp)
	sc 0
	b .set_errno
	bclr 20, 0, 0
