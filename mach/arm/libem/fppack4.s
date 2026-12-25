! Round and pack a float.
! See fppack8.s for the conventions.
!
! .pack4 is jumped to with nothing on the stack:
!	R0	fraction, the leading one in bit 30; bit 0 is set if there were
!		ones below it
!	R1	exponent with its bias, any value
!	R8	bit 31: the sign
! .norm4 takes any fraction in R0 but zero.

.define .pack4, .norm4, .inf4, .nan4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.norm4:
	CMP R0, #0
	BLT 1F
	CMP R0, #0x8000
	MOV.LO R0, R0, LSL#16
	SUB.LO R1, R1, #16
	CMP R0, #0x800000
	MOV.LO R0, R0, LSL#8
	SUB.LO R1, R1, #8
	CMP R0, #0x8000000
	MOV.LO R0, R0, LSL#4
	SUB.LO R1, R1, #4
	CMP R0, #0x20000000
	MOV.LO R0, R0, LSL#2
	SUB.LO R1, R1, #2
	CMP R0, #0x40000000
	MOV.LO R0, R0, LSL#1
	SUB.LO R1, R1, #1
	BAL .pack4
1:
	AND R2, R0, #1
	ORR R0, R2, R0, LSR#1
	ADD R1, R1, #1
.pack4:
	SUB R1, R1, #1			! the leading one adds 1
	CMP R1, #254
	BHS 2F
1:
	MOV R2, R0, LSL#25
	MOV R0, R0, LSR#7
	CMP R2, #0x80000000
	MOV.EQ.S R2, R0, LSR#1		! a tie: up if odd
	ADC R0, R0, R1, LSL#23
	AND R8, R8, #0x80000000
	ORR R0, R0, R8
	MOV R15, R14
2:
	CMP R1, #0
	BLT 3F
.inf4:
	AND R0, R8, #0x80000000
	ORR R0, R0, #0x7F000000
	ORR R0, R0, #0x800000
	MOV R15, R14
3:					! subnormal: 1 - exponent to the right
	RSB R1, R1, #0
	CMP R1, #31
	MOV.HI R1, #31
	RSB R3, R1, #32
	MOV.S R3, R0, LSL R3
	MOV R0, R0, LSR R1
	ORR.NE R0, R0, #1
	MOV R1, #0
	BAL 1B
.nan4:
	MOV R0, #0x7F000000
	ORR R0, R0, #0xC00000
	MOV R15, R14
