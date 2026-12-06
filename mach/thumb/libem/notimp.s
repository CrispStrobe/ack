! * Trap for the operations this backend does not implement (floating point).
! *
! * The table selects patterns for every IR node the C front end can produce,
! * so a program that uses floats compiles and links, but the helper it calls
! * is this one: a breakpoint with a recognisable immediate, which stops the
! * debugger (or qemu) at a known instruction instead of computing garbage.
! * r0 holds the first argument, for identification in the register dump.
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
