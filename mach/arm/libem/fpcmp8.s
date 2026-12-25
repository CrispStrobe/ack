! Compare: -1, 0 or 1; 1 if one is not a number.
! See fppack8.s for the conventions.

.define .cmf8
.define .rcmf8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cmf8:
	LDMFD R12<, {R0,R1,R2,R3}	! b, a
.rcmf8:
	MOV R8, R1, LSL#1
	MOV R11, R3, LSL#1
	CMP R8, #0xFF000000		! perhaps infinite or not a number
	CMP.LO R11, #0xFF000000
	BHS 3F
1:
	ORR R8, R8, R11
	ORR R8, R8, R0
	ORR.S R8, R8, R2
	BEQ 2F				! 0 and -0
	TEQ R1, R3
	BMI 4F
	CMP R3, R1
	CMP.EQ R2, R0
	MOV.HI R0, #1
	MOV.LO R0, #0
	MVN.LO R0, #0
	BEQ 2F
	CMP R3, #0
	RSB.LT R0, R0, #0
	MOV R15, R14
2:
	MOV R0, #0
	MOV R15, R14
4:					! different signs
	MOV R0, R3, ASR#31
	ORR R0, R0, #1
	MOV R15, R14
3:
	MVN.S R8, R8, ASR#21
	BNE 5F
	ORR.S R8, R0, R1, LSL#12
	BNE 6F
5:
	MVN.S R8, R11, ASR#21
	BNE 5F
	ORR.S R8, R2, R3, LSL#12
	BNE 6F
5:
	MOV R8, R1, LSL#1
	BAL 1B
6:
	MOV R0, #1
	MOV R15, R14
