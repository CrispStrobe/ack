! Divide floats.
! See fppack8.s for the conventions.

.define .dvf4
.define .rdvf4
.extern .pack4, .inf4, .nan4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.dvf4:
	LDMFD R12<, {R0,R1}		! b, a
.rdvf4:
	EOR R8, R0, R1
	AND.S R2, R0, #0x7F800000	! exponents
	AND.NE.S R3, R1, #0x7F800000
	TEQ.NE R2, #0x7F800000
	TEQ.NE R3, #0x7F800000
	BEQ 5F
1:
	MOV R3, R3, ASR#23
	SUB R3, R3, R2, ASR#23
	ADD R3, R3, #0x4000		! the difference may be negative
	AND R8, R8, #0x80000000
	ORR R8, R8, R3
	BIC R0, R0, #0xFF000000
	ORR R0, R0, #0x800000
	BIC R1, R1, #0xFF000000
	ORR R1, R1, #0x800000
	CMP R1, R0			! 1 <= a / b < 2
	MOV.LO R1, R1, LSL#1
	SUB.LO R8, R8, #1
	STMFD R12<, {R0,R1,R14}
	! R1 = 2^62 / R0, a little less: see fpdiv8.s
	MOV R0, R0, LSL#8
	MOV R1, #0xBB000000
	SUB R1, R1, R0, LSR#1
	UMULL R11, R2, R1, R0
	RSB R2, R2, #0x80000000
	UMULL R11, R3, R1, R2
	MOV R1, R3, LSL#2
	UMULL R11, R2, R1, R0
	RSB R2, R2, #0x80000000
	UMULL R11, R3, R1, R2
	MOV R1, R3, LSL#2
	UMULL R11, R2, R1, R0
	RSB R2, R2, #0x80000000
	UMULL R11, R3, R1, R2
	MOV R1, R3, LSL#2
	SUB R1, R1, #4
	LDMFD R12<, {R2,R3,R14}		! b, a
	MOV R0, R3, LSL#3
	UMULL R11, R0, R1, R0		! 26 bits of the quotient
	MUL R11, R0, R2
	RSB R3, R11, R3, LSL#25		! what is left
2:
	CMP R3, R2
	SUB.HS R3, R3, R2
	ADD.HS R0, R0, #1
	BHS 2B
	CMP R3, #0
	MOV R0, R0, LSL#5
	ORR.NE R0, R0, #1
	BIC R1, R8, #0x80000000
	SUB R1, R1, #0x3F80		! bias
	SUB R1, R1, #1
	BAL .pack4
5:
	AND R3, R1, #0x7F800000
	TEQ R3, #0x7F800000
	BNE 6F
	MOV.S R11, R1, LSL#9
	BNE .nan4
	TEQ R2, #0x7F800000
	BEQ .nan4
	BAL .inf4
6:
	TEQ R2, #0x7F800000
	BNE 7F
	MOV.S R11, R0, LSL#9
	BNE .nan4
	BAL 8F
7:					! zero or subnormal
	MOV.S R11, R0, LSL#1
	BEQ 9F
	MOV.S R11, R1, LSL#1
	BEQ 8F
	CMP R2, #0
	BNE 3F
	MOV R2, #0x800000
2:
	MOV R0, R0, LSL#1
	SUB R2, R2, #0x800000
	TST R0, #0x800000
	BEQ 2B
3:
	CMP R3, #0
	BNE 1B
	MOV R3, #0x800000
2:
	MOV R1, R1, LSL#1
	SUB R3, R3, #0x800000
	TST R1, #0x800000
	BEQ 2B
	BAL 1B
9:					! divided by zero
	MOV.S R11, R1, LSL#1
	BEQ .nan4
	BAL .inf4
8:					! zero
	AND R0, R8, #0x80000000
	MOV R15, R14
