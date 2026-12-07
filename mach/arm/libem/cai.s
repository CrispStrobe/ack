! $Id$
!
! Indirect call for the ARM backend.
!
! The code generator used to load the callee's address into a register and
! branch through it, but ncgg may keep another stack value in that same
! register (the table's scratch register R11) while the call arguments are
! being pushed, which destroyed the address.  Instead the address stays on
! the EM stack and this helper pops it at the last moment:
!
!	BAL .cai	(caller; LR is the return address)
! .cai:	LDMFD R12<, {R11}	(address is on top of the stack)
!	MOV R15, R11		(the callee returns to LR as usual)
!
! Arguments are below the address, so the callee sees its first argument at
! the EM stack pointer.

.define .cai

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cai:
	LDMFD R12<, {R11}
	MOV R15, R11
