! Add and subtract doubles.
! See fppack8.s for the conventions.

.define .adf8, .sbf8
.define .radf8, .rsbf8
.extern .pack8, .norm8, .nan8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.sbf8:
	LDMFD R12<, {R0,R1,R2,R3}
.rsbf8:
	EOR R1, R1, #0x80000000
	BAL 1F
.adf8:
	LDMFD R12<, {R0,R1,R2,R3}	! b, a
.radf8:
1:
	STMFD R12<, {R4,R5,R14}
	MOV R4, R3, LSL#1
	CMP R4, R1, LSL#1		! the larger one is a
	CMP.EQ R2, R0
	BHS 2F
	MOV R11, R3
	MOV R3, R1
	MOV R1, R11
	MOV R11, R2
	MOV R2, R0
	MOV R0, R11
	MOV R4, R3, LSL#1
2:
	MOV R5, R1, LSL#1
	AND R8, R3, #0x80000000		! the sign; bit 0: subtract
	EOR R14, R1, R3
	ORR R8, R8, R14, LSR#31
	MVN.S R11, R4, ASR#21
	BEQ 7F
	MOV R4, R4, LSR#21		! exponents
	MOV.S R5, R5, LSR#21
	BEQ 5F
	BIC R1, R1, #0xFF000000
	BIC R1, R1, #0xE00000
	ORR R1, R1, #0x100000
3:
	BIC R3, R3, #0xFF000000
	BIC R3, R3, #0xE00000
	ORR R3, R3, #0x100000
4:
	SUB R5, R4, R5			! shift b
	CMP R5, #32
	BHS 6F
	RSB R11, R5, #32
	MOV R14, R0, LSL R11		! what falls out
	MOV R0, R0, LSR R5
	ORR R0, R0, R1, LSL R11
	MOV R1, R1, LSR R5
0:
	TST R8, #1
	BNE 1F
	ADD.S R0, R0, R2
	ADC R1, R1, R3
	MOV R2, R14
	MOV R3, R4
	CMP R1, #0x200000
	BLO .pack8
	ADD R3, R3, #1
	MOV.S R1, R1, LSR#1
	MOV.S R0, R0, RRX
	MOV.S R2, R2, RRX
	ORR.CS R2, R2, #1
	BAL .pack8
1:
	RSB.S R14, R14, #0
	SBC.S R0, R2, R0
	SBC R1, R3, R1
	MOV R2, R14
	MOV R3, R4
	CMP R1, #0x100000
	BHS .pack8
	ADD.S R2, R2, R2		! after this nothing is below it, or
	ADC.S R0, R0, R0		! the leading one is in its place
	ADC R1, R1, R1
	SUB R3, R3, #1
	CMP R1, #0x100000
	BHS .pack8
	ORR.S R11, R0, R1
	BNE .norm8
	LDMFD R12<, {R4,R5,R15}		! +0
5:					! b is zero or subnormal
	ORR.S R11, R0, R1, LSL#1
	BEQ 8F
	BIC R1, R1, #0x80000000
	MOV R5, #1
	CMP R4, #0
	BNE 3B
	MOV R4, #1
	BIC R3, R3, #0x80000000
	BAL 4B
6:
	CMP R5, #55
	BHS 1F
	SUB R5, R5, #32
	RSB R11, R5, #32
	MOV.S R14, R0, LSL R11
	MOV R14, R1, LSL R11
	ORR R14, R14, R0, LSR R5
	ORR.NE R14, R14, #1
	MOV R0, R1, LSR R5
	MOV R1, #0
	BAL 0B
1:					! b is too small to matter
	MOV R0, R2
	MOV R1, R3
	MOV R2, #0
	MOV R3, R4
	BAL .pack8
7:					! a is infinite or not a number
	ORR.S R11, R2, R3, LSL#12
	ORR.NE R3, R3, #0x80000
	BNE 9F
	TST R8, #1
	BEQ 9F
	CMP R4, R5
	BEQ .nan8
	BAL 9F
8:					! b is zero
	ORR.S R11, R2, R3, LSL#1
	BNE 9F
	TST R8, #1
	MOV.NE R3, #0			! 0 - 0 is +0
9:
	MOV R0, R2
	MOV R1, R3
	LDMFD R12<, {R4,R5,R15}
