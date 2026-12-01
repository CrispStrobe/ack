#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! The code window (mach/i51/README, sections 2 and 9; I51-PLAN M3.7).
! On the platforms whose descr passes be -c, the EM addresses
! 0x8000..0xFF7F name code memory: 0x8000 + c is the code byte at c.
! mach/i51/be puts `rom` data there (string literals, floating
! constants, case tables) and reads a known address with MOVC; a pointer
! that may lie in the window is read through these routines. Nothing
! writes there: a checked store into the window traps (.dptrwin). On the
! other platforms nothing calls them.

.define .cwchk, .cwin, .rdb, .ldp16, .xcopyp, .cwld32

! Before a MOVX read at DPTR in library code (be -l): DPTR in the window?
.cwchk:
	mov a,DPH
	jb ACC7,.cwin
	ret

! DPTR (DPH bit 7 set) in the window: copy the two code bytes there to
! the free xdata just below the EM stack pointer and point DPTR at the
! copy, so that the MOVX reads that follow (one or two bytes) read them.
! The next push overwrites the copy; interrupt handlers have an EM stack
! of their own. DPTR in 0xFF80..0xFFFF (SFRs) traps EMEMFLT. Changes A,
! C and DPTR only.
.cwin:
	mov a,DPH
	cjne a,#0xff,1f
	mov a,DPL
	jnb ACC7,1f
	ljmp .dptrwin
1:
	anl DPH,#0x7f		! the code address
	mov a,#1
	movc a,@a+dptr
	push ACC
	clr a
	movc a,@a+dptr
	push ACC
	mov a,.spl		! DPTR := SP - 2
	add a,#0xfe
	mov DPL,a
	mov a,.sph
	addc a,#0xff
	mov DPH,a
	pop ACC
	movx @dptr,a
	inc dptr
	pop ACC
	movx @dptr,a
	mov a,DPL		! back to SP - 2
	jnz 2f
	dec DPH
2:
	dec DPL
	ret

! A := the byte at the EM address DPTR, xdata or window; DPTR kept.
.rdb:
	mov a,DPH
	jb ACC7,1f
	movx a,@dptr
	ret
1:
	anl DPH,#0x7f
	clr a
	movc a,@a+dptr
	orl DPH,#0x80
	ret

! R6:R7 := the word at the EM address DPTR, xdata or window; DPTR += 2
! (.ld16 for descriptors and tables that may be `rom`).
.ldp16:
	mov a,DPH
	jb ACC7,1f
	ljmp .ld16
1:
	anl DPH,#0x7f
	clr a
	movc a,@a+dptr
	mov r6,a
	mov a,#1
	movc a,@a+dptr
	mov r7,a
	inc dptr
	inc dptr
	orl DPH,#0x80
	ret

! .xcopy whose source .t0:.t1 may lie in the window: copy R2:R3 bytes
! to .t2:.t3.
.xcopyp:
	mov a,.t1
	jb ACC7,1f
	ljmp .xcopy
1:
	anl .t1,#0x7f
2:
	mov a,r2
	orl a,r3
	jz 4f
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
	mov a,r2
	jnz 3f
	dec r3
3:
	dec r2
	sjmp 2b
4:
	ret

! Push the 4 bytes at the window address DPTR (lde/ldf through a pointer).
.cwld32:
	anl DPH,#0x7f
	clr a
	movc a,@a+dptr
	mov r4,a
	mov a,#1
	movc a,@a+dptr
	mov r5,a
	mov a,#2
	movc a,@a+dptr
	mov r6,a
	mov a,#3
	movc a,@a+dptr
	mov r7,a
	ljmp .push32
