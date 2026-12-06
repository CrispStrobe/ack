#
! stdin reads the port-0 input buffer, one byte per call.

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text
.define __sys_rawread
__sys_rawread:
	in a, 0
	ld e, a
	ld d, 0
	ret
