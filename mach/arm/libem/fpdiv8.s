! Divide doubles.
! See fppack8.s for the conventions.

.define .dvf8
.define .rdvf8
.extern .pack8, .inf8, .nan8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.dvf8:
	LDMFD R12<, {R0,R1,R2,R3}	! b, a
.rdvf8:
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
	SUB R4, R5, R4
	ADD R4, R4, #0x4000		! the difference may be negative
	ORR R8, R8, R4
	BIC R1, R1, #0xFF000000
	BIC R1, R1, #0xE00000
	ORR R1, R1, #0x100000
	BIC R3, R3, #0xFF000000
	BIC R3, R3, #0xE00000
	ORR R3, R3, #0x100000
	CMP R3, R1			! 1 <= a / b < 2
	CMP.EQ R2, R0
	BHS 2F
	ADD.S R2, R2, R2
	ADC R3, R3, R3
	SUB R8, R8, #1
2:
	STMFD R12<, {R6,R7}
	! R5 = 2^62 / R4, a little less: three steps of Newton's method
	MOV R4, R1, LSL#11
	ORR R4, R4, R0, LSR#21
	MOV R5, #0xBB000000
	SUB R5, R5, R4, LSR#1
	UMULL R11, R14, R5, R4
	RSB R14, R14, #0x80000000
	UMULL R11, R6, R5, R14
	MOV R5, R6, LSL#2
	UMULL R11, R14, R5, R4
	RSB R14, R14, #0x80000000
	UMULL R11, R6, R5, R14
	MOV R5, R6, LSL#2
	UMULL R11, R14, R5, R4
	RSB R14, R14, #0x80000000
	UMULL R11, R6, R5, R14
	MOV R5, R6, LSL#2
	SUB R5, R5, #4
	! 27 bits of the quotient, R6, and what is left of a
	MOV R11, R3, LSL#10
	ORR R11, R11, R2, LSR#22
	UMULL R14, R6, R11, R5
	MOV R6, R6, LSR#3
	UMULL R11, R14, R6, R0
	MLA R14, R6, R1, R14
	MOV R3, R3, LSL#26
	ORR R3, R3, R2, LSR#6
	MOV R2, R2, LSL#26
	SUB.S R2, R2, R11
	SBC R3, R3, R14
	! 27 more, R7; what is left may be a little more than twice b
	MOV R11, R3, LSL#9
	ORR R11, R11, R2, LSR#23
	UMULL R14, R7, R11, R5
	MOV R7, R7, LSR#1
	UMULL R11, R14, R7, R0
	MLA R14, R7, R1, R14
	MOV R3, R3, LSL#27
	ORR R3, R3, R2, LSR#5
	MOV R2, R2, LSL#27
	SUB.S R2, R2, R11
	SBC R3, R3, R14
2:					! the estimate was not too large
	CMP R3, R1
	CMP.EQ R2, R0
	BLO 3F
	SUB.S R2, R2, R0
	SBC R3, R3, R1
	ADD R7, R7, #1
	BAL 2B
3:
	ORR R11, R2, R3
	ADD.S R0, R7, R6, LSL#27
	MOV R1, R6, LSR#5
	ADC R1, R1, #0
	MOV.S R1, R1, LSR#1
	MOV.S R0, R0, RRX
	MOV R2, #0
	MOV R2, R2, RRX
	CMP R11, #0
	ORR.NE R2, R2, #1
	LDMFD R12<, {R6,R7}
	BIC R3, R8, #0x80000000
	SUB R3, R3, #0x3C00		! bias
	SUB R3, R3, #1
	BAL .pack8
5:
	AND R5, R14, R3, LSR#20
	TEQ R5, R14
	BNE 6F
	ORR.S R11, R2, R3, LSL#12
	BNE .nan8
	TEQ R4, R14
	BEQ .nan8
	BAL .inf8
6:
	TEQ R4, R14
	BNE 7F
	ORR.S R11, R0, R1, LSL#12
	BNE .nan8
	BAL 8F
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
9:					! divided by zero
	ORR.S R11, R2, R3, LSL#1
	BEQ .nan8
	BAL .inf8
8:					! zero
	MOV R0, #0
	MOV R1, R8
	LDMFD R12<, {R4,R5,R15}
