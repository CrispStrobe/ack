! Split a float into exponent, on top, and fraction from 0.5 to 1.
! See fppack8.s for the conventions.

.define .fef4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.fef4:
	LDMFD R12<, {R1}
	AND R8, R1, #0x80000000
	MOV.S R2, R1, LSL#1
	MOV R0, #0
	BEQ 4F
	CMP R2, #0xFF000000		! infinite or not a number
	BHS 4F
	MOV.S R0, R2, LSR#24
	BEQ 2F
1:
	SUB R0, R0, #126
	BIC R1, R1, #0xFF000000
	BIC R1, R1, #0x800000
	ORR R1, R1, R8
	ORR R1, R1, #0x3F000000
4:
	STMFD R12<, {R0,R1}
	MOV R15, R14
2:
	MOV R0, #1			! subnormal
3:
	MOV R1, R1, LSL#1
	SUB R0, R0, #1
	TST R1, #0x800000
	BEQ 3B
	BAL 1B
