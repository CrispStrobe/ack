! Add and subtract floats.
! See fppack8.s for the conventions.

.define .adf4, .sbf4
.define .radf4, .rsbf4
.extern .pack4, .norm4, .nan4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.sbf4:
	LDMFD R12<, {R0,R1}
.rsbf4:
	EOR R0, R0, #0x80000000
	BAL 1F
.adf4:
	LDMFD R12<, {R0,R1}		! b, a
.radf4:
1:
	MOV R2, R1, LSL#1
	CMP R2, R0, LSL#1		! the larger one is a
	BHS 2F
	MOV R11, R0
	MOV R0, R1
	MOV R1, R11
	MOV R2, R1, LSL#1
2:
	MOV R3, R0, LSL#1
	AND R8, R1, #0x80000000		! the sign; bit 0: subtract
	EOR R11, R0, R1
	ORR R8, R8, R11, LSR#31
	CMP R2, #0xFF000000
	BHS 7F
	MOV R2, R2, LSR#24		! exponents
	MOV.S R3, R3, LSR#24
	BEQ 5F
	MOV R0, R0, LSL#7		! leading one to bit 30
	ORR R0, R0, #0x40000000
	BIC R0, R0, #0x80000000
3:
	MOV R11, R1, LSL#7
	ORR R11, R11, #0x40000000
	BIC R11, R11, #0x80000000
4:
	SUB R3, R2, R3			! shift b
	CMP R3, #31
	MOV.HI R3, #31
	RSB R1, R3, #32
	MOV.S R1, R0, LSL R1
	MOV R0, R0, LSR R3
	ORR.NE R0, R0, #1
	MOV R1, R2
	TST R8, #1
	BNE 1F
	ADD.S R0, R0, R11
	BPL .pack4
	AND R2, R0, #1
	ORR R0, R2, R0, LSR#1
	ADD R1, R1, #1
	BAL .pack4
1:
	RSB.S R0, R0, R11
	BNE .norm4
	MOV R15, R14			! +0
5:					! b is zero or subnormal
	MOV.S R0, R0, LSL#1
	BEQ 8F
	MOV R0, R0, LSL#6
	MOV R3, #1
	CMP R2, #0
	BNE 3B
	MOV R2, #1
	MOV R11, R1, LSL#7
	BIC R11, R11, #0x80000000
	BAL 4B
7:					! a is infinite or not a number
	ORR.HI R0, R1, #0x400000
	MOV.HI R15, R14
	MOV R0, R1
	TST R8, #1
	MOV.EQ R15, R14
	CMP R2, R3
	BEQ .nan4
	MOV R15, R14
8:					! b is zero
	MOV R0, R1
	MOV.S R11, R1, LSL#1
	MOV.NE R15, R14
	TST R8, #1
	MOV.NE R0, #0			! 0 - 0 is +0
	MOV R15, R14
