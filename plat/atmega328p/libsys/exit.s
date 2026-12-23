! void _exit(int status): stop at the boot terminal with the status in
! r24:r25, where an emulator reads it.
.sect .text; .sect .rom; .sect .data; .sect .bss
.define __exit
.extern avr_terminal

.sect .text
__exit:
	cli
	in r30, 0x3d
	in r31, 0x3e
	ldd r24, Z+3
	ldd r25, Z+4
	jmp avr_terminal
