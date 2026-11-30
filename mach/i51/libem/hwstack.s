#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! The 8051 stack for coroutines (Modula-2 TRANSFER, lang/m2/libm2/par_misc.e).
! Return addresses live on the hardware stack in idata (STACK0+1 up to SP),
! which every coroutine shares; topsave and topload copy the EM stack
! only, so they call these to save and restore the hardware stack too.
! Layout in xdata: one count byte, then idata STACK0+1 onwards.
! Called like EM procedures: argument at SP, result in .fra.

.define _i51_hwsize, _i51_hwsave, _i51_hwload

! unsigned i51_hwsize(void): bytes i51_hwsave will need.
_i51_hwsize:
	mov a,HSP
	clr c
	subb a,#STACK0+2	! without our own return address
	add a,#1		! and the count byte
	mov .fra,a
	mov .fra+1,#0
	ret

! void i51_hwsave(char* dst): the caller's hardware stack to dst.
_i51_hwsave:
	mov DPL,.spl
	mov DPH,.sph
	lcall .ld16
	mov DPL,r6
	mov DPH,r7
	mov a,HSP
	clr c
	subb a,#STACK0+2	! count, without our return address
	movx @dptr,a
	inc dptr
	mov r2,a
	mov r0,#STACK0+1
	jz 2f
1:
	mov a,@r0
	movx @dptr,a
	inc dptr
	inc r0
	djnz r2,1b
2:
	ret

! void i51_hwload(char* src): restore the hardware stack i51_hwsave saved,
! then return to the caller on top of it.
_i51_hwload:
	pop .t1			! our return address
	pop .t0
	mov DPL,.spl
	mov DPH,.sph
	lcall .ld16
	mov DPL,r6
	mov DPH,r7
	movx a,@dptr
	inc dptr
	mov r2,a
	mov r0,#STACK0+1
	jz 2f
1:
	movx a,@dptr
	mov @r0,a
	inc dptr
	inc r0
	djnz r2,1b
2:
	dec r0
	mov HSP,r0		! the saved SP
	push .t0
	push .t1
	ret
