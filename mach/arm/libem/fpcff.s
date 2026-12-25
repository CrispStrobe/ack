! Convert between float and double.
! See fppack8.s for the conventions.

.define .cff48, .cff84
.define .rcff48, .rcff84
.extern .pack4, .nan4, .inf4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cff48:
	LDMFD R12<, {R0}
.rcff48:
	MOV R2, R0
	AND R8, R2, #0x80000000
	MOV R3, R2, LSL#1
	MOV R0, R2, LSL#29
	MOV R1, R3, LSR#4
	MOV.S R11, R3, LSR#24		! exponent
	BEQ 1F
	CMP R11, #255
	BEQ 2F
	ADD R1, R1, #0x38000000		! 1023 - 127
	ORR R1, R1, R8
	MOV R15, R14
1:
	CMP R3, #0
	MOV.EQ R1, R8
	MOV.EQ R15, R14
	MOV R11, #0x38000000		! subnormal
	ADD R11, R11, #0x100000
3:
	MOV R3, R3, LSL#1
	SUB R11, R11, #0x100000
	TST R3, #0x1000000
	BEQ 3B
	BIC R3, R3, #0x1000000
	MOV R0, R3, LSL#28
	ADD R1, R11, R3, LSR#4
	ORR R1, R1, R8
	MOV R15, R14
2:					! infinite or not a number
	ORR R1, R1, #0x70000000
	MOV.S R3, R2, LSL#9
	ORR.NE R1, R1, #0x80000
	ORR R1, R1, R8
	MOV R15, R14
.cff84:
	LDMFD R12<, {R0,R1}
.rcff84:
	MOV R8, R1
	MOV R2, R1, LSL#1
	MOV.S R2, R2, LSR#21
	BEQ 1F				! far too small
	MVN R3, R1, LSL#1
	MOV.S R3, R3, LSR#21
	BEQ 2F
	MOV R3, R1, LSL#10
	ORR R3, R3, #0x40000000
	BIC R3, R3, #0x80000000
	ORR R3, R3, R0, LSR#22
	MOV.S R0, R0, LSL#10
	ORR.NE R3, R3, #1
	MOV R0, R3
	SUB R1, R2, #0x380
	BAL .pack4
1:
	AND R0, R8, #0x80000000
	MOV R15, R14
2:
	ORR.S R3, R0, R1, LSL#12
	BNE .nan4
	BAL .inf4
