#
.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

! The kernel calls this with a signal number in r4, and with the address of its
! sigreturn code in ra. ACK expects arguments on the stack.

.define __sigbr
__sigbr:
	addiu sp, sp, -16
	sw ra, 12(sp)
	sw r4, 0(sp)
	jal __sigrun
	nop
	lw ra, 12(sp)
	addiu sp, sp, 16
	jr ra
	nop
