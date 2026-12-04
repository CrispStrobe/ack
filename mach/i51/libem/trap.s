#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Traps. A handler set with sig is called with the trap number as its
! argument and is disarmed while it runs; rtt returns to the code after
! the trapping instruction. Without a handler the platform's .fatal runs.
! The handler and the ignore mask are variables in xdata (.bss, zero at
! reset), linked with the routines that use them.

.define .trap, .trapu, .trp, .sig, .sim, .lim, .rtt, .unimp

! Trap number in R6:R7.
.trap:
	mov a,r7
	jnz 2f
	mov a,r6
	add a,#0xf0
	jc 2f			! traps 16 and up cannot be ignored
	mov a,r6		! ignored if bit r6 of the mask is set
	mov dptr,#.trap_m
	jnb 0xe3,1f		! ACC.3: the high byte
	inc dptr
1:
	anl a,#7
	mov r5,a
	inc r5
	movx a,@dptr
	sjmp 4f
3:
	rr a
4:
	djnz r5,3b
	jb 0xe0,5f		! ACC.0
2:
	ljmp .trapu
5:
	ret
.sect .bss
.trap_m:	.space 2		! ignored-trap mask, low byte first
.sect .text

! A trap that is not ignored; the runtime raises those that cannot be
! (16 and up) here directly, so a program without ignorable traps does
! not link .trap.
.trapu:
	anl .tf,#0xe3		! clear HIN, HOUT, HIN2
	mov dptr,#.trap_h		! the handler, disarmed while it runs
	movx a,@dptr
	mov r4,a
	clr a
	movx @dptr,a
	inc dptr
	movx a,@dptr
	mov r5,a
	clr a
	movx @dptr,a
	mov a,r4
	orl a,r5
	jnz 4f
	ljmp .fatal
4:
	lcall .push16		! argument: the trap number
	mov DPL,r4
	mov DPH,r5
	clr a
	jmp @a+dptr		! the handler's rtt returns to our caller
.sect .bss
.trap_h:	.space 2		! trap handler procedure, 0 = none
.sect .text

.trp:
	lcall .pop16
	ljmp .trap

! Push the old handler, install the popped one (-2: none).
.sig:
	lcall .pop16
	mov a,r6
	mov r2,a
	mov a,r7
	mov r3,a
	mov dptr,#.trap_h
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
	lcall .push16
	mov a,r2
	cjne a,#0xfe,1f
	mov a,r3
	cjne a,#0xff,1f
	mov r2,#0
	mov r3,#0
1:
	mov dptr,#.trap_h
	mov a,r2
	movx @dptr,a
	inc dptr
	mov a,r3
	movx @dptr,a
	ret

.sim:
	lcall .pop16
	mov dptr,#.trap_m
	mov a,r6
	movx @dptr,a
	inc dptr
	mov a,r7
	movx @dptr,a
	ret
.lim:
	mov dptr,#.trap_m
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
	ljmp .push16

! Return from a trap handler: unwind its frame and drop the argument.
.rtt:
	mov dptr,#0
	lcall .retn
	lcall .pop16
	ret

.unimp:
	mov r6,#EILLINS
	mov r7,#0
	ljmp .trapu
