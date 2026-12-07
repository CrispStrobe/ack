!  $Id$ 
!
! EM trap handling and monitor stubs for plat/linuxarm.
!
! The 1990 ARM backend expected these from the RiscOS monitor library
! (mach/arm/libmon).  Here a trap writes a message to stderr and exits with
! the trap number plus one, and the EM monitor instruction traps as well.

.define _EmTrp, _EmMon, _IgnoreMask, _TrpReg, _Lineno, _Filna, _RegHp

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .bss
_IgnoreMask:
	.space 4
_TrpReg:
	.space 4
_Lineno:
	.space 4
_Filna:
	.space 4
_RegHp:
	.space 4

.sect .data
trpmsg:
	.ascii "em: run-time trap\n"
trpmsglen = 18

.sect .text

_EmMon:
_EmTrp:
	! write(2, trpmsg, trpmsglen)
	MOV R0, #2
	ADR R1, trpmsg
	MOV R2, #trpmsglen
	MOV R7, #4
	SWI 0

	! _exit(trap number + 1)
	LDR R0, [R12]
	ADD R0, R0, #1
	MOV R7, #1
	SWI 0
