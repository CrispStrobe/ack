! * Trap for the operations this backend does not implement: division of
! * 8-byte integers. The helper it calls is this one: a breakpoint with a
! * recognisable immediate, which stops the debugger (or qemu) at a known
! * instruction instead of computing garbage. r0 holds the first argument,
! * for identification in the register dump.
!

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

.define .notimp
.notimp:
	bkpt	0x1f
1:
	b	1b
