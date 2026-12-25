! Multiply floats.
! See fppack8.s for the conventions.

.define .mlf4
.define .rmlf4
.extern .pack4, .inf4, .nan4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.mlf4:
	LDMFD R12<, {R0,R1}		! b, a
.rmlf4:
	EOR R8, R0, R1
	AND.S R2, R0, #0x7F800000	! exponents
	AND.NE.S R3, R1, #0x7F800000
	TEQ.NE R2, #0x7F800000
	TEQ.NE R3, #0x7F800000
	BEQ 5F
1:
	MOV R0, R0, LSL#8		! leading ones in bit 31 and 30
	ORR R0, R0, #0x80000000
	MOV R1, R1, LSL#7
	ORR R1, R1, #0x40000000
	BIC R1, R1, #0x80000000
	MOV R2, R2, ASR#23
	ADD R2, R2, R3, ASR#23
	UMULL R3, R11, R0, R1
	CMP R3, #0
	ORR.NE R11, R11, #1
	SUB R1, R2, #126		! bias
	MOV R0, R11
	TST R0, #0x40000000
	BNE .pack4
	MOV R0, R0, LSL#1
	SUB R1, R1, #1
	BAL .pack4
5:
	AND R3, R1, #0x7F800000
	TEQ R2, #0x7F800000
	BNE 6F
	MOV.S R11, R0, LSL#9
	BNE .nan4
	MOV.S R11, R1, LSL#1		! infinite: a must not be zero
	BEQ .nan4
	CMP R11, #0xFF000000
	BHI .nan4
	BAL .inf4
6:
	TEQ R3, #0x7F800000
	BNE 7F
	MOV.S R11, R1, LSL#9
	BNE .nan4
	MOV.S R11, R0, LSL#1
	BEQ .nan4
	BAL .inf4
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
8:
9:					! zero
	AND R0, R8, #0x80000000
	MOV R15, R14
