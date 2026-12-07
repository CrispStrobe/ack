! Out-of-range BL test, module B: the callee, placed in .rom so that
! `led -b1:...` can move it 64 MB away from the caller.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define _f

.sect .rom
_f:
	movs	r0, #30
	bx	lr
