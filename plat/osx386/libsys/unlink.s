! Darwin BSD syscall 10, bsd/kern/syscalls.master in Apple's XNU sources.
.sect .text
.define _unlink
_unlink:
	mov eax, 10
	int 0x80
	jb .set_errno
	ret
