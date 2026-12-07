! Two-module link test, module B: the callee and the data object.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define _f
.define _g

.sect .text
_f:
	movs	r0, #30
	bx	lr

.sect .data
_g:
	.data4 12
