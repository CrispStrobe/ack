#
.sect .text
.sect .rom
.sect .data
.sect .bss

! The kernel calls this with a signal number in R0. It puts the state of the
! program, which sigreturn takes back, at R13. But R13 is the frame pointer of
! ACK, with the local variables below it; so signal() has the kernel use a stack
! of its own, __sigstk, with all signals blocked. This moves the state to the
! EM stack (R12 still points to it), so that __sigstk is free for the next
! signal, allows the signals that were allowed before, and calls __sigrun with
! the number on the EM stack.

NR_sigreturn = 119
NR_sigprocmask = 126
SIG_SETMASK = 2
UC_SIGMASK = 104			! in the state

.sect .text

.define __sigbr
__sigbr:
	MOV R6, R0
	ADR R1, __sigstk
	ADD R1, R1, #4096
	SUB R2, R1, R13
	SUB R12, R12, R2
	SUB R12, R12, #4		! the loop may copy a word more
	BIC R12, R12, #7		! the kernel wants this
	MOV R3, R12
1:
	LDMFD R13<, {R4,R5}
	STMIA R3<, {R4,R5}
	CMP R13, R1
	BLO 1B
	MOV R13, R12

	MOV R7, #NR_sigprocmask
	MOV R0, #SIG_SETMASK
	ADD R1, R13, #UC_SIGMASK
	MOV R2, #0
	SWI 0

	STMFD R12<, {R6}
	BAL.L __sigrun
	MOV R7, #NR_sigreturn		! R13 points to the state again
	SWI 0

.sect .bss
	.align 8
.define __sigstk
__sigstk:
	.space 4100
