! Convert integers to float: .cSSDD, from SS to DD bytes, i signed, u unsigned.
! See fppack8.s for the conventions.

.define .cif44, .cuf44, .cif84, .cuf84
.define .rcif44, .rcuf44, .rcif84, .rcuf84
.extern .norm4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cif44:
	LDMFD R12<, {R0}
.rcif44:
	AND.S R8, R0, #0x80000000
	RSB.NE R0, R0, #0
	BAL 1F
.cuf44:
	LDMFD R12<, {R0}
.rcuf44:
	MOV R8, #0
1:
	MOV R1, #157			! 127 + 30
	CMP R0, #0
	BNE .norm4
	MOV R15, R14
.cif84:
	LDMFD R12<, {R0,R1}
.rcif84:
	AND.S R8, R1, #0x80000000
	BEQ 1F
	RSB.S R0, R0, #0
	RSC R1, R1, #0
	BAL 1F
.cuf84:
	LDMFD R12<, {R0,R1}
.rcuf84:
	MOV R8, #0
1:
	CMP R1, #0
	MOV R3, R1
	MOV R1, #157
	BNE 2F
	CMP R0, #0
	BNE .norm4
	MOV R15, R14
2:					! more than 32 bits
	ADD R1, R1, #32
2:					! two bits more than a float has
	CMP R3, #0x8000000
	MOV.LO R3, R3, LSL#4
	ORR.LO R3, R3, R0, LSR#28
	MOV.LO R0, R0, LSL#4
	SUB.LO R1, R1, #4
	BLO 2B
	CMP R0, #0
	MOV R0, R3
	ORR.NE R0, R0, #1
	BAL .norm4
