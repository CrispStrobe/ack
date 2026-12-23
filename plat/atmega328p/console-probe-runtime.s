! Console probe only. Initialization here covers the fixtures' unbuffered
! UART writes. It supplies neither the BASIC language runtime nor Pascal I/O.
.sect .text; .sect .rom; .sect .data; .sect .bss
.define __ini, __ini_trp, __setchan, __hlt, __goto_err, _uartwrite, __prstr, __nl
.define .ignmask, __errsym, __erlsym
.extern .avr_putc, avr_probe_init
.sect .text
__ini:
__ini_trp:
	jmp avr_probe_init
__setchan:
	ret
__hlt:
__goto_err:
	cli
1:	rjmp 1b

_uartwrite:
	in r30, 0x3d
	in r31, 0x3e
	ldd r24, Z+3
	jmp .avr_putc

__prstr:
	in r30, 0x3d
	in r31, 0x3e
	ldd r26, Z+3
	ldd r27, Z+4
	movw r30, r26
	ld r26, Z+
	ld r27, Z+
	adiw r30, 2
	ld r20, Z+
	ld r21, Z+
1:
	mov r18, r20
	or r18, r21
	breq 2f
	ld r24, X+
	call .avr_putc
	subi r20, 1
	sbci r21, 0
	rjmp 1b
2:	ret
__nl:
	ldi r24, 10
	jmp .avr_putc

.sect .bss
.ignmask:
	.space 2

__errsym:
	.space 2
__erlsym:
	.space 2
