! Multiply floats and split the product: integer part on top, fraction.
! See fppack8.s for the conventions.

.define .fif4
.extern .mlf4, .sbf4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.fif4:
	LDMFD R12<, {R0,R1}
	STMFD R12<, {R0,R1,R14}
	STMFD R12<, {R0,R1}
	BAL.L .mlf4
	AND R8, R0, #0x80000000
	MOV R2, R0, LSL#1
	MOV R2, R2, LSR#24
	SUB.S R2, R2, #127		! exponent
	MOV.LT R1, R0
	MOV.LT R0, R8
	BLT 1F
	RSB.S R3, R2, #23		! bits of the fraction
	BLE 2F
	MOV R1, R0
	MOV R0, R0, LSR R3
	MOV R0, R0, LSL R3
	STR R0, [R12,#0]
	STMFD R12<, {R0,R1}
	STR R8, [R12,#12]
	BAL.L .sbf4
	LDR R8, [R12,#4]		! a zero has the sign of the product
	ORR R1, R0, R8
	LDR R0, [R12,#0]
	BAL 1F
2:					! no fraction; not a number stays that
	MOV R1, R8
	CMP R2, #128
	BNE 1F
	MOV.S R3, R0, LSL#9
	MOV.NE R1, R0
1:
	LDR R14, [R12,#8]
	ADD R12, R12, #12
	STMFD R12<, {R0,R1}
	MOV R15, R14
