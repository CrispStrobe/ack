! Console probe only. Initialization here covers the fixtures' unbuffered
! UART writes. It supplies neither the BASIC language runtime nor Pascal I/O.
.sect .text; .sect .rom; .sect .data; .sect .bss
.define _ini, _ini_trp, _setchan, _hlt, _goto_err, uartwrite, _prstr, _nl
.define .ignmask, _errsym, _erlsym
.extern _avr_putc, avr_probe_init
.sect .text
_ini:
_ini_trp:
	jmp avr_probe_init
_setchan:
	ret
_hlt:
_goto_err:
	cli
1:	rjmp 1b

uartwrite:
	in r30, 0x3d
	in r31, 0x3e
	ldd r24, Z+3
	jmp _avr_putc

_prstr:
	in r30, 0x3d
	in r31, 0x3e
	ldd r26, Z+3
	ldd r27, Z+4
	movw r30, r26
	lpm r26, Z+
	lpm r27, Z+
	adiw r30, 2
	lpm r20, Z+
	lpm r21, Z+
1:
	mov r18, r20
	or r18, r21
	breq 2f
	ld r24, X+
	call _avr_putc
	subi r20, 1
	sbci r21, 0
	rjmp 1b
2:	ret
_nl:
	ldi r24, 10
	jmp _avr_putc

.sect .bss
.ignmask:
	.space 2

_errsym:
	.space 2
_erlsym:
	.space 2
