! Convert double to an eight-byte integer: truncate; what does not fit gives the nearest value.
! See fppack8.s for the conventions.

.define .cfi88, .cfu88
.define .rcfi88, .rcfu88

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cfi88:
	LDMFD R12<, {R0,R1}
.rcfi88:
	MOV R11, #1
	BAL 1F
.cfu88:
	LDMFD R12<, {R0,R1}
.rcfu88:
	MOV R11, #0
1:
	MOV R8, R1
	MOV R2, R1, LSL#1
	MOV R2, R2, LSR#21
	SUB R2, R2, #0x3FC
	SUB.S R2, R2, #3		! exponent
	BLT 7F
	CMP R11, #0
	BNE 1F
	CMP R8, #0
	BLT 7F
1:
	ADD R3, R11, R2
	CMP R3, #64
	BGE 5F
	MOV R1, R1, LSL#11		! leading one to bit 63
	ORR R1, R1, #0x80000000
	ORR R1, R1, R0, LSR#21
	MOV R0, R0, LSL#11
	RSB R2, R2, #63			! to the right
	CMP R2, #32
	MOV.GE R0, R1
	MOV.GE R1, #0
	SUB.GE R2, R2, #32
	RSB R3, R2, #32
	MOV R0, R0, LSR R2
	ORR R0, R0, R1, LSL R3
	MOV R1, R1, LSR R2
	CMP R8, #0
	MOV.GE R15, R14
	RSB.S R0, R0, #0
	RSC R1, R1, #0
	MOV R15, R14
5:
	MVN R2, R8, LSL#1
	MOV.S R2, R2, LSR#21
	BNE 6F
	ORR.S R2, R0, R8, LSL#12
	BNE 7F				! not a number
6:
	MVN R0, #0
	CMP R11, #0
	MVN.EQ R1, #0
	MVN.NE R1, #0x80000000
	CMP R8, #0
	MVN.LT R0, R0
	MVN.LT R1, R1
	MOV R15, R14
7:
	MOV R0, #0
	MOV R1, #0
	MOV R15, R14
