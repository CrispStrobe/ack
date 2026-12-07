! Thumb bit test, module B: the reset entry point and the callee whose
! address module A takes.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define _reset
.define _f
.extern _main
.extern exit_with_r0

.sect .text
.thumb_func
_reset:
	bl	_main
	bl	exit_with_r0

.thumb_func
_f:
	movs	r0, #42
	bx	lr
