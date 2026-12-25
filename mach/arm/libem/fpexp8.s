! Split a double into exponent, on top, and fraction from 0.5 to 1.
! See fppack8.s for the conventions.

.define .fef8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.fef8:
	LDMFD R12<, {R1,R2}
	AND R8, R2, #0x80000000
	MOV R0, R2, LSL#1
	MOV.S R0, R0, LSR#21
	BEQ 2F
	MVN R3, R2, LSL#1
	MOV.S R3, R3, LSR#21
	MOV.EQ R0, #0			! infinite or not a number
	BEQ 4F
1:
	SUB R0, R0, #0x3FC
	SUB R0, R0, #2
	BIC R2, R2, #0xFF000000
	BIC R2, R2, #0xF00000
	ORR R2, R2, R8
	ORR R2, R2, #0x3F000000
	ORR R2, R2, #0xE00000
4:
	STMFD R12<, {R0,R1,R2}
	MOV R15, R14
2:
	ORR.S R3, R1, R2, LSL#1
	BEQ 4B
	MOV R0, #1			! subnormal
3:
	ADD.S R1, R1, R1
	ADC R2, R2, R2
	SUB R0, R0, #1
	TST R2, #0x100000
	BEQ 3B
	BAL 1B
