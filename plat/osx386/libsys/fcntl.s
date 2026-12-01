! Apple XNU xnu-792 bsd/kern/syscalls.master: fcntl is syscall 92.
.sect .text
.define _fcntl
_fcntl:
	mov eax, 92
	int 0x80
	jb .set_errno
	ret
