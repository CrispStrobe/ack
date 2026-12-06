.define .dvu

.sect .text

.dvu:
	LDMFD R12<,{R0,R1}		! divisor in R0, dividend in R1
	STMFD R12<,{R4,R5}
	CMP R0,#0
	BEQ divbyzero
	MOV R2,#0			! remainder
	MOV R3,#0			! quotient
	MOV R4,#32			! bit counter
DVU22:
	ADD.S R1,R1,R1			! dividend <<= 1, C = bit shifted out
	ADC   R2,R2,R2			! remainder = 2*remainder + bit
	ADD.S R3,R3,R3			! quotient <<= 1
	CMP   R2,R0			! remainder >= divisor?
	BCC   1F
	SUB   R2,R2,R0
	ORR   R3,R3,#1
1:
	SUB.S R4,R4,#1
	BNE   DVU22
	LDMFD R12<,{R4,R5}
	MOV R15,R14
divbyzero:
	MOV R0,#6
	STMFD R12<,{R0}
	BAL _EmTrp
