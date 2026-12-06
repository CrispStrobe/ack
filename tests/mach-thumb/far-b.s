.sect .text
.sect .rom
.sect .data
.sect .bss
.define _f
.sect .rom
_f:
	movs r0, #30
	bx lr
