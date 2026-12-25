! Convert eight-byte integers to double.
! See fppack8.s for the conventions.

.define .cif88, .cuf88
.define .rcif88, .rcuf88
.extern .norm8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cif88:
	LDMFD R12<, {R0,R1}
.rcif88:
	AND.S R8, R1, #0x80000000
	BEQ 1F
	RSB.S R0, R0, #0
	RSC R1, R1, #0
	BAL 1F
.cuf88:
	LDMFD R12<, {R0,R1}
.rcuf88:
	MOV R8, #0
1:
	ORR.S R11, R0, R1
	MOV.EQ R15, R14
	STMFD R12<, {R4,R5,R14}
	MOV R3, #0x430			! 1023 + 52
	ORR R3, R3, #3
	BAL .norm8
