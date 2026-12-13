#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Read-only data in code memory (mach/i51/README, section 9): objects
! mach/i51/be proved are only read (rodata_scan) live in .rom at their
! plain code address and are read with MOVC. be reads one or two bytes
! inline; these routines read four bytes and copy blocks.

.define .cld32, .cld32b, .cpush32, .bcopyc, .blmc

! R4..R7 := the 4 code bytes at DPTR (R4 lowest).
.cld32:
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
	ret

! The same into R0..R3 (R0 lowest).
.cld32b:
	clr a
	movc a,@a+dptr
	mov r0,a
	mov a,#1
	movc a,@a+dptr
	mov r1,a
	mov a,#2
	movc a,@a+dptr
	mov r2,a
	mov a,#3
	movc a,@a+dptr
	mov r3,a
	ret

! Push the 4 code bytes at DPTR on the EM stack (lde).
.cpush32:
	lcall .cld32
	ljmp .push32

! Copy R1 bytes (1 to 255) from code memory at DPTR to xdata at R2:R3
! (be: a short blm from rodata).
.bcopyc:
#ifdef DUALDPTR
	xrl AUXR1,#1		! the destination in the other data pointer
	mov DPL,r2
	mov DPH,r3
	xrl AUXR1,#1
1:
	clr a
	movc a,@a+dptr
	inc dptr
	xrl AUXR1,#1
	movx @dptr,a
	inc dptr
	xrl AUXR1,#1
	djnz r1,1b
#else
1:
	clr a
	movc a,@a+dptr
	inc dptr
	xch a,r2
	xch a,DPL
	xch a,r2
	xch a,r3
	xch a,DPH
	xch a,r3
	movx @dptr,a
	inc dptr
	mov a,r2
	xch a,DPL
	mov r2,a
	mov a,r3
	xch a,DPH
	mov r3,a
	djnz r1,1b
#endif
	ret

! blm from rodata: pop the destination, pop the source (a code address),
! copy DPTR bytes forwards.
.blmc:
	mov r2,DPL
	mov r3,DPH
	lcall .pop16
	mov .t2,r6
	mov .t3,r7
	lcall .pop16
	mov DPL,r6
	mov DPH,r7
1:
	mov a,r2
	orl a,r3
	jz 3f
	clr a
	movc a,@a+dptr
	inc dptr
	push DPL
	push DPH
	mov DPL,.t2
	mov DPH,.t3
	movx @dptr,a
	inc dptr
	mov .t2,DPL
	mov .t3,DPH
	pop DPH
	pop DPL
	mov a,r2
	jnz 2f
	dec r3
2:
	dec r2
	sjmp 1b
3:
	ret

! write(fd, buf, n) -> n with buf in code memory (be: "loc n; lae S;
! <fd>; cal $write" with S rodata becomes a call of __writec): the
! console's write (mon.s), reading MOVC. The register entries as write's.
.define ___writec, .R4___writec, .R6___writec
___writec:
	mov DPL,.spl
	mov DPH,.sph
	inc dptr
	inc dptr		! past fd
	movx a,@dptr
	mov r4,a		! buf
	inc dptr
	movx a,@dptr
	mov r5,a
	inc dptr
	ljmp .wrcn

.R4___writec:
	mov DPL,.spl
	mov DPH,.sph
.wrcn:				! DPTR at n
	movx a,@dptr
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a
	ljmp .R6___writec

.R6___writec:
	mov .fra,r2		! n, also the result
	mov .fra+1,r3
	mov DPL,r4
	mov DPH,r5
	inc r2			! R3:R2 plus 1 each: DJNZ on both
	inc r3
	sjmp 2f
1:
	clr a
	movc a,@a+dptr
	inc dptr
	lcall .putc		! (boot.s: changes A only)
2:
	djnz r2,1b
	djnz r3,1b
	ret
