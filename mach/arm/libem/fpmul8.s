! Multiply doubles.
! See fppack8.s for the conventions.

.define .mlf8
.define .rmlf8
.extern .pack8, .inf8, .nan8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.mlf8:
	LDMFD R12<, {R0,R1,R2,R3}	! b, a
.rmlf8:
	STMFD R12<, {R4,R5,R14}
	EOR R8, R1, R3
	AND R8, R8, #0x80000000
	MOV R14, #0xFF
	ORR R14, R14, #0x700
	AND.S R4, R14, R1, LSR#20	! exponents
	AND.NE.S R5, R14, R3, LSR#20
	TEQ.NE R4, R14
	TEQ.NE R5, R14
	BEQ 5F
1:
	ADD R4, R4, R5
	ORR R8, R8, #0x4000		! the sum may be negative
	ADD R8, R8, R4
	BIC R1, R1, #0xFF000000
	BIC R1, R1, #0xE00000
	ORR R1, R1, #0x100000
	MOV R3, R3, LSL#11		! a: leading one in bit 63
	ORR R3, R3, #0x80000000
	ORR R3, R3, R2, LSR#21
	MOV R2, R2, LSL#11
	UMULL R4, R5, R0, R2		! R4: bits 0-31
	UMULL R11, R14, R1, R2
	ADD.S R5, R5, R11
	ADC R14, R14, #0
	MOV R2, #0
	UMLAL R5, R2, R0, R3		! R5: bits 32-63
	ADD.S R0, R14, R2
	MOV R14, #0
	ADC R14, R14, #0
	UMLAL R0, R14, R1, R3		! R14:R0: bits 64-116
	MOV R1, R14
	MOV R2, R5
	CMP R4, #0
	ORR.NE R2, R2, #1
	BIC R3, R8, #0x80000000
	SUB R3, R3, #0x4400		! bias
	ADD R3, R3, #2
	TST R1, #0x100000
	BNE .pack8
	SUB R3, R3, #1
	ADD.S R2, R2, R2
	ADC.S R0, R0, R0
	ADC R1, R1, R1
	BAL .pack8
5:
	AND R5, R14, R3, LSR#20
	TEQ R4, R14
	BNE 6F
	ORR.S R11, R0, R1, LSL#12
	BNE .nan8
	ORR.S R11, R2, R3, LSL#1	! infinite: a must not be zero
	BEQ .nan8
	TEQ R5, R14
	BNE .inf8
	ORR.S R11, R2, R3, LSL#12
	BNE .nan8
	BAL .inf8
6:
	TEQ R5, R14
	BNE 7F
	ORR.S R11, R2, R3, LSL#12
	BNE .nan8
	ORR.S R11, R0, R1, LSL#1
	BEQ .nan8
	BAL .inf8
7:					! subnormal numbers
	ORR.S R11, R0, R1, LSL#1
	BEQ 9F
	ORR.S R11, R2, R3, LSL#1
	BEQ 8F
	CMP R4, #0
	BNE 3F
	MOV R4, #1
2:
	ADD.S R0, R0, R0
	ADC R1, R1, R1
	SUB R4, R4, #1
	TST R1, #0x100000
	BEQ 2B
3:
	CMP R5, #0
	BNE 1B
	MOV R5, #1
2:
	ADD.S R2, R2, R2
	ADC R3, R3, R3
	SUB R5, R5, #1
	TST R3, #0x100000
	BEQ 2B
	BAL 1B
8:
9:					! zero
	MOV R0, #0
	MOV R1, R8
	LDMFD R12<, {R4,R5,R15}
