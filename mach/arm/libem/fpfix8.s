! Convert double to integer: truncate; what does not fit gives the nearest value.
! See fppack8.s for the conventions.

.define .cfi84, .cfu84
.define .rcfi84, .rcfu84

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cfi84:
	LDMFD R12<, {R0,R1}
.rcfi84:
	MOV R2, R1, LSL#1
	MOV R2, R2, LSR#21
	SUB R2, R2, #0x3FC
	SUB.S R2, R2, #3		! exponent
	MOV.LT R0, #0
	MOV.LT R15, R14
	RSB.S R2, R2, #31
	BLE 1F
	MOV R3, R1, LSL#11
	ORR R3, R3, #0x80000000
	ORR R3, R3, R0, LSR#21
	MOV R0, R3, LSR R2
	CMP R1, #0
	RSB.LT R0, R0, #0
	MOV R15, R14
1:
	MOV R2, R1, LSL#1
	MVN.S R2, R2, ASR#21
	BNE 2F
	ORR.S R2, R0, R1, LSL#12
	MOV.NE R0, #0			! not a number
	MOV.NE R15, R14
2:
	CMP R1, #0
	MOV.LT R0, #0x80000000
	MVN.GE R0, #0x80000000
	MOV R15, R14
.cfu84:
	LDMFD R12<, {R0,R1}
.rcfu84:
	CMP R1, #0
	MOV.LT R0, #0
	MOV.LT R15, R14
	MOV R2, R1, LSR#20
	SUB R2, R2, #0x3FC
	SUB.S R2, R2, #3
	MOV.LT R0, #0
	MOV.LT R15, R14
	RSB.S R2, R2, #31
	BLT 1F
	MOV R3, R1, LSL#11
	ORR R3, R3, #0x80000000
	ORR R3, R3, R0, LSR#21
	MOV R0, R3, LSR R2
	MOV R15, R14
1:
	MVN R2, R1, LSL#1
	MOV.S R2, R2, LSR#21
	MVN.NE R0, #0
	MOV.NE R15, R14
	ORR.S R2, R0, R1, LSL#12
	MOV.NE R0, #0
	MVN.EQ R0, #0
	MOV R15, R14
