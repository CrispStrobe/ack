! Multiply doubles and split the product: integer part on top, fraction.
! See fppack8.s for the conventions.

.define .fif8
.extern .mlf8, .sbf8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.fif8:
	STMFD R12<, {R14}
	LDR R0, [R12,#4]
	LDR R1, [R12,#8]
	LDR R2, [R12,#12]
	LDR R3, [R12,#16]
	STMFD R12<, {R0,R1,R2,R3}
	BAL.L .mlf8
	MOV R2, R1, LSL#1
	MOV R2, R2, LSR#21
	SUB R2, R2, #0x3FC
	SUB.S R2, R2, #3		! exponent
	AND R8, R1, #0x80000000
	BLT 1F
	RSB.S R3, R2, #52		! bits of the fraction
	BLE 2F
	STR R0, [R12,#12]
	STR R1, [R12,#16]
	CMP R3, #32
	MOV.GE R0, #0
	SUB.GE R3, R3, #32
	MOV.GE R1, R1, LSR R3
	MOV.GE R1, R1, LSL R3
	MOV.LT R0, R0, LSR R3
	MOV.LT R0, R0, LSL R3
	STR R0, [R12,#4]
	STR R1, [R12,#8]
	LDR R2, [R12,#12]
	LDR R3, [R12,#16]
	STMFD R12<, {R0,R1,R2,R3}
	BAL.L .sbf8
	LDR R8, [R12,#8]		! a zero has the sign of the product
	AND R8, R8, #0x80000000
	ORR R1, R1, R8
	STR R0, [R12,#12]
	STR R1, [R12,#16]
	LDMFD R12<, {R15}
1:
	STR R0, [R12,#12]
	STR R1, [R12,#16]
	MOV R0, #0
	STR R0, [R12,#4]
	STR R8, [R12,#8]
	LDMFD R12<, {R15}
2:
	STR R0, [R12,#4]
	STR R1, [R12,#8]
	CMP R2, #0x400			! no fraction; not a number stays that
	BNE 3F
	ORR.S R3, R0, R1, LSL#12
	BNE 4F
3:
	MOV R0, #0
	MOV R1, R8
4:
	STR R0, [R12,#12]
	STR R1, [R12,#16]
	LDMFD R12<, {R15}
