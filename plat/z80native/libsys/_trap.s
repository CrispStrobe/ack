#
#include "asm.h"
! EM trap handler for the Z80 bench. Same contract as plat/cpm's, but the
! user handler address lives in RAM (code runs from ROM, so the CP/M
! version's inline self-modifying slot cannot be used). A fatal trap writes
! 0xEE to the port-0 latch and halts.

.define .trp, trapproc

! Trap numbers not already exported by errno.s.
.define EARRAY, EIOVFL, EFOVFL, EFUNFL, EFDIVZ, EIUND, EFUND, ECONV, EMON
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
	EMON    = 25
	EUNIMPL = 63

.sect .bss
.comm trapproc, 2

.sect .text
.trp:
	! Match the A-register ABI used by TRP and the generated error wrappers.
	! The handler's word-sized argument stays above our return address.
	ld h, 0
	ld l, a
	push hl
	cp 16
	jp nc, 3f		! jump if trap cannot be ignored
	ex de, hl		! de = trap number
	ld hl, (ignmask)
	push hl			! set to be tested
	push de
	call .inn2		! de = 1 if bit is set, 0 otherwise
	ld a, e
	rra
	jp nc, 3f		! jump if trap should not be ignored
	pop hl			! remove trap number
	ret
3:
	ld hl, (trapproc)
	ld a, l
	or h
	jp z, 1f		! no user handler
	xor a
	ld (trapproc), a	! trapproc := 0
	ld (trapproc+1), a
	ld de, 2f
	push de
	jp (hl)			! call user defined trap handler
2:
	pop de
	ret
1:
	ld a, 0xEE
	ld (.latch), a
	out 0, a
	di
4:
	halt
	jp 4b
