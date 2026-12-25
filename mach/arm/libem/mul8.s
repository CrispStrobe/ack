!  $Id$ 
!
! 64-bit multiplication for the ARM (mach/arm/libem): the low 64 bits of
! a 64 by 64 bit product, which is the same bit pattern for signed and
! unsigned operands.
!
! Entry (EM stack, low word on top):  a0 a1 b0 b1
! Exit: product in R1:R0; the arguments are popped.

.define .mli8, .mlu8
.define .rmli8, .rmlu8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.mli8:
.mlu8:
	LDMFD R12<, {R0,R1,R2,R3}	! a0 a1 b0 b1
.rmli8:
.rmlu8:
	STMFD R12<, {R4,R5}

	UMULL R4, R5, R0, R2		! a0*b0
	MLA   R5, R0, R3, R5		! += high part of a0*b1
	MLA   R5, R1, R2, R5		! += high part of a1*b0
	! a1*b1 only affects bits above 64 and is dropped: this is the
	! low half of the product, which is what EM asks for.

	MOV   R0, R4
	MOV   R1, R5

	LDMFD R12<, {R4,R5}
	MOV R15, R14
