!
! 32-bit division for the ARM (mach/arm/libem).
!
! Entry (EM stack): the divisor on top, the dividend below it. Both are popped.
! Exit: the quotient in R3, the remainder in R2. R0, R1 and R11 are changed.

.define .dvu, .dvi

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.dvi:
	LDMFD R12<,{R1,R2}		! divisor in R1, dividend in R2
	AND.S R11,R1,#0x80000000	! R11 negative: negate the quotient
	RSB.NE R1,R1,#0
	CMP R2,#0
	RSB.LT R2,R2,#0
	EOR.LT R11,R11,#0x80000000
	ORR.LT R11,R11,#1		! bit 0 of R11: negate the remainder
	BAL 1F
.dvu:
	LDMFD R12<,{R1,R2}
	MOV R11,#0
1:
	CMP R1,#0
	BEQ 9F
	MOV R3,#0			! quotient
	MOV R0,#1			! value of the lowest quotient bit
2:					! shift until R2 < 16 * R1
	CMP R1,R2,LSR #4
	MOV.LS R1,R1,ASL #4
	MOV.LS R0,R0,ASL #4
	BLS 2B
3:					! four bits of the quotient
	CMP R1,R2,LSR #3		! is 8 * R1 <= R2? This can not overflow.
	SUB.LS R2,R2,R1,ASL #3
	ADD.LS R3,R3,R0,ASL #3
	CMP R1,R2,LSR #2
	SUB.LS R2,R2,R1,ASL #2
	ADD.LS R3,R3,R0,ASL #2
	CMP R1,R2,LSR #1
	SUB.LS R2,R2,R1,ASL #1
	ADD.LS R3,R3,R0,ASL #1
	CMP R1,R2
	SUB.LS R2,R2,R1
	ADD.LS R3,R3,R0
	MOV.S R0,R0,LSR #4
	MOV.NE R1,R1,LSR #4
	BNE 3B

	CMP R11,#0
	RSB.LT R3,R3,#0
	TST R11,#1
	RSB.NE R2,R2,#0			! the remainder has the sign of the dividend
	MOV R15,R14
9:
	MOV R0,#6			! EIDIVZ
	STMFD R12<,{R0}
	BAL _EmTrp
