#
/* VideoCore IV EM trap dispatch. See Copyright in the ACK root. */
#include "videocore.h"

.sect .text
.define .trap
.trap:
	! TRP supplies one stack word, unlike an ordinary C call. Preserve the
	! machine state used by an EM helper while the language handler runs.
	push r0-r14, lr
	ld r0, 64(sp)
	b.hs r0, #16, dispatch
	ld r1, .ignmask
	lsr r1, r0
	and r1, #1
	b.ne r1, #0, returned
dispatch:
	ld r1, .trppc
	b.eq r1, #0, unhandled
	mov r2, #0
	st r2, .trppc
	add r1, gp
	push r0
	bl r1
	add sp, #4
returned:
	! Move the saved return PC over the consumed trap number, then restore
	! all working registers and return with the EM stack one word shorter.
	ld r0, 60(sp)
	st r0, 64(sp)
	pop r0-r14
	add sp, #4
	pop pc
unhandled:
	! The platform exit contract receives the status in r0. Do not silently
	! continue an unhandled trap or invent a return value for it.
	b __exit
