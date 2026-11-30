#
! On the bench, stdout bytes are written to the port-0 output latch:
! it is the machine's only output device.

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text
.define __sys_rawwrite
__sys_rawwrite:
	lxi h, 2
	dad sp
	mov a, m
	sta .latch
	out 0
	ret
