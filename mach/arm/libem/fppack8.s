! Round and pack a double.
!
! Floating point for the ARM (fp*.s): IEEE single and double precision in
! ARMv4 instructions, rounded to nearest with ties to even, with subnormal
! numbers, infinities and quiet NaNs. Nothing traps.
!
! The operands are on the EM stack, the second one on top, the low word of a
! double on top of its high word. The routines take them from there and
! return the result in R0, a double or an eight-byte integer in R1:R0. They
! change R0-R3, R8, R11 and R14 only.
!
! Every routine .xyz but .fif and .fef has a second entry .rxyz that takes the
! operands in registers: the second one of two in R0, or R1:R0, and the first
! one in the next. mach/arm/top uses it.
!
! .pack8 is jumped to, with R4, R5 and the return address on the stack:
!	R1:R0	fraction, the leading one in bit 20 of R1
!	R2	the bits below it; bit 0 is set if there were ones further down
!	R3	exponent with its bias, any value
!	R8	bit 31: the sign
! .norm8 takes any fraction in R1:R0 but zero, and no bits below it.

.define .pack8, .norm8, .inf8, .nan8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.norm8:
	CMP R1, #0
	BNE 1F
	MOV R1, R0
	MOV R0, #0
	SUB R3, R3, #32
1:
	MOV R2, #0			! leading zeros
	MOV R11, R1
	CMP R11, #0x10000
	MOV.LO R11, R11, LSL#16
	ADD.LO R2, R2, #16
	CMP R11, #0x1000000
	MOV.LO R11, R11, LSL#8
	ADD.LO R2, R2, #8
	CMP R11, #0x10000000
	MOV.LO R11, R11, LSL#4
	ADD.LO R2, R2, #4
	CMP R11, #0x40000000
	MOV.LO R11, R11, LSL#2
	ADD.LO R2, R2, #2
	CMP R11, #0
	ADD.GE R2, R2, #1
	SUB R3, R3, R2
	ADD R3, R3, #11
	RSB R11, R2, #32		! leading one to bit 31
	MOV R1, R1, LSL R2
	ORR R1, R1, R0, LSR R11
	MOV R0, R0, LSL R2
	MOV R2, R0, LSL#21		! and to bit 20
	MOV R0, R0, LSR#11
	ORR R0, R0, R1, LSL#21
	MOV R1, R1, LSR#11
.pack8:
	SUB R3, R3, #1			! the leading one adds 1
	CMP R3, #0x7F0
	BHS 2F
1:
	CMP R2, #0x80000000
	MOV.EQ.S R2, R0, LSR#1		! a tie: up if odd
	ADC.S R0, R0, #0
	ADC R1, R1, R3, LSL#20
	AND R8, R8, #0x80000000
	ORR R1, R1, R8
	LDMFD R12<, {R4,R5,R15}
2:
	CMP R3, #0
	BLT 3F
	SUB R11, R3, #0x7F0
	CMP R11, #14
	BLO 1B
.inf8:
	MOV R0, #0
	AND R1, R8, #0x80000000
	ORR R1, R1, #0x7F000000
	ORR R1, R1, #0xF00000
	LDMFD R12<, {R4,R5,R15}
3:					! subnormal: 1 - exponent to the right
	RSB R3, R3, #0
	CMP R3, #64
	MOV.HS R0, #0
	MOV.HS R1, #0
	MOV.HS R2, #0
	MOV.HS R3, #0
	CMP R3, #32
	BLO 4F
	CMP R2, #0
	MOV R2, R0
	ORR.NE R2, R2, #1
	MOV R0, R1
	MOV R1, #0
	SUB R3, R3, #32
4:
	RSB R11, R3, #32
	MOV.S R4, R2, LSL R11
	MOV R2, R2, LSR R3
	ORR R2, R2, R0, LSL R11
	ORR.NE R2, R2, #1
	MOV R0, R0, LSR R3
	ORR R0, R0, R1, LSL R11
	MOV R1, R1, LSR R3
	MOV R3, #0
	BAL 1B
.nan8:
	MOV R0, #0
	MOV R1, #0x7F000000
	ORR R1, R1, #0xF80000
	LDMFD R12<, {R4,R5,R15}
