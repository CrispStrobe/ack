#
! $Source$
! $State$
! $Revision$
!
! Perform a Linux/ARM EABI system call:
!   op in R7, arguments in R0,R1,R2, "swi 0", result in R0.
! Errors are returned as -errno; the ACK wants errno set and -1 returned.
!
! R4-R7 are register variable registers in the ACK's ARM calling convention,
! so R7 (which the kernel wants for the call number) is saved and restored.

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

.define __syscall, .r___syscall

__syscall:
	! The arguments are on the EM stack, the first one at the stack
	! pointer; the caller removes them.
	LDMIA R12, {R0,R1,R2,R3}	! op and arguments

	! The entry for calls with arguments in registers, see
	! mach/arm/top/fn_args.c.
.r___syscall:
	STMFD R12<, {R7}
	MOV R7, R0		! syscall number
	MOV R0, R1
	MOV R1, R2
	MOV R2, R3
	SWI 0
	LDMFD R12<, {R7}

	CMP R0, #0
	MOV.GE R15, R14		! success: R0 holds the result

	RSB R0, R0, #0		! R0 = errno

	! It just so happens that errnos 1-34 are the same in Linux as in the ACK.
	CMP R0, #1
	BLT 1F
	CMP R0, #34
	BGT 1F
2:
	ADR R1, _errno
	STR R0, [R1]
	MVN R0, #0		! return -1
	MOV R15, R14
1:
	! All other errnos become EINVAL for now.
	MOV R0, #22
	BAL 2B
