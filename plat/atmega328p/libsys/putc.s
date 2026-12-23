! void avr_putc(int c): send one byte with the boot console.
.sect .text; .sect .rom; .sect .data; .sect .bss
.define _avr_putc
.extern .avr_putc

.sect .text
_avr_putc:
	in r30, 0x3d
	in r31, 0x3e
	ldd r24, Z+3
	jmp .avr_putc
