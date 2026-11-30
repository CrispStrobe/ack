#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Reading constants from code memory (MOVC): the C functions of
! <i51code.h>. They are called like any EM procedure -- arguments on the
! EM stack, first argument lowest -- but need no frame: they read their
! arguments at SP and return through .fra (the caller's lfr).

.define _code_read8, _code_read16, _code_memcpy

! unsigned char code_read8(const void* p)
_code_read8:
	mov DPL,.spl
	mov DPH,.sph
	lcall .ld16		! p
	mov DPL,r6
	mov DPH,r7
	clr a
	movc a,@a+dptr
	mov .fra,a
	mov .fra+1,#0
	ret

! unsigned int code_read16(const void* p)
_code_read16:
	mov DPL,.spl
	mov DPH,.sph
	lcall .ld16
	mov DPL,r6
	mov DPH,r7
	clr a
	movc a,@a+dptr
	mov .fra,a
	mov a,#1
	movc a,@a+dptr
	mov .fra+1,a
	ret

! void* code_memcpy(void* dst, const void* src, unsigned int n)
_code_memcpy:
	mov DPL,.spl
	mov DPH,.sph
	lcall .ld16
	mov .t2,r6		! dst
	mov .t3,r7
	mov .fra,r6		! returned
	mov .fra+1,r7
	lcall .ld16
	mov .t0,r6		! src (code)
	mov .t1,r7
	lcall .ld16		! n
1:
	mov a,r6
	orl a,r7
	jz 3f
	mov DPL,.t0
	mov DPH,.t1
	clr a
	movc a,@a+dptr
	inc dptr
	mov .t0,DPL
	mov .t1,DPH
	mov DPL,.t2
	mov DPH,.t3
	movx @dptr,a
	inc dptr
	mov .t2,DPL
	mov .t3,DPH
	mov a,r6
	jnz 2f
	dec r7
2:
	dec r6
	sjmp 1b
3:
	ret
