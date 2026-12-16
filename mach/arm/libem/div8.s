!  $Id$ 
!
! 64-bit division for the ARM (mach/arm/libem).
!
! Entry (EM stack; the divisor is on top, low word of each value on top):
! b0 b1 a0 a1   (a = dividend, b = divisor)
! Exit: quotient (.dvu8 .dvi8) or remainder (.rmu8 .rmi8) in R1:R0.
! The arguments are popped; the result is left in registers for the code
! generator to push (see the dvu/rmu/dvi/rmi eight-byte patterns in
! ncg/table).

.define .dvu8, .dvi8, .rmu8, .rmi8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.dvu8:
	STMFD R12<, {R14}
	MOV R10, #0			! unsigned
	MOV R11, #0			! quotient
	BAL.L 1F
.rmu8:
	STMFD R12<, {R14}
	MOV R10, #0			! unsigned
	MOV R11, #1			! remainder
	BAL.L 1F
.dvi8:
	STMFD R12<, {R14}
	MOV R10, #1			! signed
	MOV R11, #0			! quotient
	BAL.L 1F
.rmi8:
	STMFD R12<, {R14}
	MOV R10, #1			! signed
	MOV R11, #1			! remainder
	BAL.L 1F
1:
	LDMFD R12<, {R14}		! caller's return address (pushed last, on top)
	LDMFD R12<, {R0,R1,R2,R3}	! b0 b1 a0 a1
	STMFD R12<, {R4,R5,R6,R7,R8,R9,R10,R11}

	MOV R4, R0			! dividend into R0:R1,
	MOV R5, R1			! divisor into R2:R3
	MOV R0, R2
	MOV R1, R3
	MOV R2, R4
	MOV R3, R5

	CMP R10, #0			! signed? take absolute values
	BEQ   4F
	CMP R1, #0
	BPL   2F
	RSB.S R0, R0, #0
	RSC   R1, R1, #0
	ORR   R10, R10, #2		! a is negative
2:
	CMP R3, #0
	BPL   4F
	RSB.S R2, R2, #0
	RSC   R3, R3, #0
	ORR   R10, R10, #4		! b is negative
4:
	CMP R2, #0
	BNE   5F
	CMP R3, #0
	BEQ   9F			! division by zero
5:
	MOV R4, #0			! R4:R5  remainder
	MOV R5, #0
	MOV R9, #0			! R9     bit 64 of the remainder
	MOV R6, #0			! R6:R7  quotient
	MOV R7, #0
	MOV R8, #64			! bit counter
6:
	ADD.S R6, R6, R6		! quotient <<= 1
	ADC   R7, R7, R7

	MOV R9, R5, LSR#31		! new high bit of the remainder
	ADD.S R4, R4, R4		! remainder <<= 1
	ADC   R5, R5, R5

	ADD.S R0, R0, R0		! dividend <<= 1 ...
	ADC.S R1, R1, R1		! ... C = bit shifted out of a1
	ADC   R4, R4, #0		! remainder |= that bit

	CMP R9, #0			! remainder (65 bits) >= divisor?
	BNE   7F
	CMP R5, R3
	BHI   7F
	BLO   8F
	CMP R4, R2
	BLO   8F
7:
	SUB.S R4, R4, R2		! remainder -= divisor
	SBC.S R5, R5, R3
	SBC   R9, R9, #0
	ORR   R6, R6, #1		! quotient |= 1
8:
	SUB.S R8, R8, #1
	BNE   6B

	CMP R11, #0			! select quotient or remainder
	MOV.EQ R0, R6
	MOV.EQ R1, R7
	MOV.NE R0, R4
	MOV.NE R1, R5

	TST R10, #1			! signed: negate the result if needed
	BEQ   3F
	CMP R11, #0
	BEQ   0F
	TST R10, #2			! remainder takes the sign of a
	BEQ   3F
	BAL   2F
0:
	AND R8, R10, #2			! quotient: signs differ?
	AND R9, R10, #4
	CMP R8, R9, LSR#1		! align the two sign bits
	BEQ   3F
2:
	RSB.S R0, R0, #0
	RSC   R1, R1, #0
3:
	LDMFD R12<, {R4,R5,R6,R7,R8,R9,R10,R11}
	MOV R15, R14

9:
	MOV R0, #6			! EIDIVZ
	STMFD R12<, {R0}
	BAL _EmTrp
