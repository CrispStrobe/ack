! Convert float to integers, by way of double.
! See fppack8.s for the conventions.

.define .cfi44, .cfu44, .cfi48, .cfu48
.define .rcfi44, .rcfu44, .rcfi48, .rcfu48
.extern .rcff48, .rcfi84, .rcfu84, .rcfi88, .rcfu88

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cfi44:
	LDMFD R12<, {R0}
.rcfi44:
	STMFD R12<, {R14}
	BAL.L .rcff48
	BAL.L .rcfi84
	LDMFD R12<, {R15}
.cfi48:
	LDMFD R12<, {R0}
.rcfi48:
	STMFD R12<, {R14}
	BAL.L .rcff48
	BAL.L .rcfi88
	LDMFD R12<, {R15}
.cfu44:
	LDMFD R12<, {R0}
.rcfu44:
	STMFD R12<, {R14}
	BAL.L .rcff48
	BAL.L .rcfu84
	LDMFD R12<, {R15}
.cfu48:
	LDMFD R12<, {R0}
.rcfu48:
	STMFD R12<, {R14}
	BAL.L .rcff48
	BAL.L .rcfu88
	LDMFD R12<, {R15}
