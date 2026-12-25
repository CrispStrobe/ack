! Convert integers to double: .cSSDD, from SS to DD bytes, i signed, u unsigned.
! See fppack8.s for the conventions.

.define .cif48, .cuf48
.define .rcif48, .rcuf48

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cif48:
	LDMFD R12<, {R0}
.rcif48:
	AND.S R8, R0, #0x80000000
	MOV.EQ R1, R0
	RSB.NE R1, R0, #0
	BAL 1F
.cuf48:
	LDMFD R12<, {R0}
.rcuf48:
	MOV R1, R0
	MOV R8, #0
1:
	CMP R1, #0
	MOV.EQ R0, #0
	MOV.EQ R15, R14
	MOV R2, #0			! leading zeros
	CMP R1, #0x10000
	MOV.LO R1, R1, LSL#16
	ADD.LO R2, R2, #16
	CMP R1, #0x1000000
	MOV.LO R1, R1, LSL#8
	ADD.LO R2, R2, #8
	CMP R1, #0x10000000
	MOV.LO R1, R1, LSL#4
	ADD.LO R2, R2, #4
	CMP R1, #0x40000000
	MOV.LO R1, R1, LSL#2
	ADD.LO R2, R2, #2
	CMP R1, #0
	MOV.GE R1, R1, LSL#1
	ADD.GE R2, R2, #1
	MOV R0, R1, LSL#21
	ORR R1, R8, R1, LSR#11
	ADD R1, R1, #0x41000000		! 1053 - R2, the leading one adds 1
	ADD R1, R1, #0xD00000
	SUB R1, R1, R2, LSL#20
	MOV R15, R14
