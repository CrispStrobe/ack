.sect .text
.sect .rom
.sect .data
.sect .bss
.extern _f
.sect .text
_main:
	bl _f
	bx lr
