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

.define .trap, .trp, .sig, .sim, .lim, .rtt, .unimp

! Trap number in R6:R7.
.trap:
	mov a,r7
	jnz 2f
	mov a,r6
	clr c
	subb a,#16
	jnc 2f			! traps 16 and up cannot be ignored
	mov a,r6		! ignored if bit r6 of .ign is set
	mov r2,a
	mov r4,.ignl
	mov r5,.ignh
1:
	mov a,r2
	jz 3f
	clr c
	mov a,r5
	rrc a
	mov r5,a
	mov a,r4
	rrc a
	mov r4,a
	dec r2
	sjmp 1b
3:
	mov a,r4
	jnb 0xe0,2f		! ACC.0
	ret
2:
	clr HIN			! not ignored: nothing is held from here on
	clr HOUT
	clr HIN2
	mov a,.trpl
	orl a,.trph
	jnz 4f
	ljmp .fatal
4:
	lcall .push16		! argument: the trap number
	mov DPL,.trpl
	mov DPH,.trph
	mov .trpl,#0
	mov .trph,#0
	ljmp .calldptr		! the handler's rtt returns to our caller

.trp:
	lcall .pop16
	sjmp .trap

! Push the old handler, install the popped one (-2: none).
.sig:
	lcall .pop16
	mov a,r6
	mov r2,a
	mov a,r7
	mov r3,a
	mov r6,.trpl
	mov r7,.trph
	lcall .push16
	mov a,r2
	cjne a,#0xfe,1f
	mov a,r3
	cjne a,#0xff,1f
	mov r2,#0
	mov r3,#0
1:
	mov .trpl,r2
	mov .trph,r3
	ret

.sim:
	lcall .pop16
	mov .ignl,r6
	mov .ignh,r7
	ret
.lim:
	mov r6,.ignl
	mov r7,.ignh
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
	ljmp .trap
