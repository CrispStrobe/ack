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
	ld hl, 2
	add hl, sp
	ld a, (hl)
	ld (.latch), a
	out 0, a
	ret
