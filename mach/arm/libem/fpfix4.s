! Convert float to integers, by way of double.
! See fppack8.s for the conventions.

.define .cfi44, .cfu44, .cfi48, .cfu48
.extern .cff48, .cfi84, .cfu84, .cfi88, .cfu88

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cfi44:
	STMFD R12<, {R14}
	LDR R0, [R12,#4]
	STMFD R12<, {R0}
	BAL.L .cff48
	STMFD R12<, {R0,R1}
	BAL.L .cfi84
	BAL 1F
.cfu44:
	STMFD R12<, {R14}
	LDR R0, [R12,#4]
	STMFD R12<, {R0}
	BAL.L .cff48
	STMFD R12<, {R0,R1}
	BAL.L .cfu84
	BAL 1F
.cfi48:
	STMFD R12<, {R14}
	LDR R0, [R12,#4]
	STMFD R12<, {R0}
	BAL.L .cff48
	STMFD R12<, {R0,R1}
	BAL.L .cfi88
	BAL 1F
.cfu48:
	STMFD R12<, {R14}
	LDR R0, [R12,#4]
	STMFD R12<, {R0}
	BAL.L .cff48
	STMFD R12<, {R0,R1}
	BAL.L .cfu88
1:
	LDMFD R12<, {R14}
	ADD R12, R12, #4
	MOV R15, R14
