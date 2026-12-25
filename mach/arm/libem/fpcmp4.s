! Compare floats: -1, 0 or 1; 1 if one is not a number.
! See fppack8.s for the conventions.

.define .cmf4
.define .rcmf4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cmf4:
	LDMFD R12<, {R0,R1}		! b, a
.rcmf4:
	MOV R2, R0, LSL#1
	MOV R3, R1, LSL#1
	CMP R2, #0xFF000000
	CMP.LS R3, #0xFF000000
	MOV.HI R0, #1
	MOV.HI R15, R14
	ORR.S R2, R2, R3
	MOV.EQ R0, #0			! 0 and -0
	MOV.EQ R15, R14
	TEQ R0, R1
	BMI 1F
	CMP R1, R0
	MOV.EQ R0, #0
	MOV.EQ R15, R14
	MOV.HI R0, #1
	MVN.LO R0, #0
	CMP R1, #0
	RSB.LT R0, R0, #0
	MOV R15, R14
1:					! different signs
	MOV R0, R1, ASR#31
	ORR R0, R0, #1
	MOV R15, R14
