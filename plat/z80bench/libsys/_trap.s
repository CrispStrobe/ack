#
#include "asm.h"
! EM trap handler for the Z80 bench. Same contract as plat/cpm's, but the
! user handler address lives in RAM (code runs from ROM, so the CP/M
! version's inline self-modifying slot cannot be used). A fatal trap writes
! 0xEE to the port-0 latch and halts.

.define .trp, .trapproc

! Trap numbers not already exported by errno.s.
.define EARRAY, EIOVFL, EFOVFL, EFUNFL, EFDIVZ, EIUND, EFUND, ECONV
.define ESTACK, EMEMFLT, EBADPTR, EBADPC, EBADLAE, EBADLIN, EBADGTO, EUNIMPL

	EARRAY	=  0
	EIOVFL	=  3
	EFOVFL	=  4
	EFUNFL	=  5
	EFDIVZ	=  7
	EIUND	=  8
	EFUND	=  9
	ECONV	= 10
	ESTACK  = 16
	EMEMFLT	= 21
	EBADPTR = 22
	EBADPC  = 23
	EBADLAE = 24
	EBADLIN = 26
	EBADGTO = 27
	EUNIMPL = 63

.sect .bss
.comm .trapproc, 2

.sect .text
.trp:
	! Match the A-register ABI used by TRP and the generated error wrappers.
	! The handler's word-sized argument stays above our return address.
	mvi h,0
	mov l,a
	push h
	cpi 16
	jnc 3f			! jump if trap cannot be ignored
	xchg			! de = trap number
	lhld .ignmask
	push h			! set to be tested
	push d
	call .inn2		! de = 1 if bit is set, 0 otherwise
	mov a,e
	rar
	jnc 3f			! jump if trap should not be ignored
	pop h			! remove trap number
	ret
3:
	lhld .trapproc
	mov a,l
	ora h
	jz 1f			! no user handler
	xra a
	sta .trapproc		! .trapproc := 0
	sta .trapproc+1
	lxi d,2f
	push d
	pchl			! call user defined trap handler
2:
	pop d
	ret
1:
	mvi a, 0xEE
	sta .latch
	out 0
	di
4:
	hlt
	jmp 4b
