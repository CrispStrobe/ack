! Verify flash-backed data and zero-initialized SRAM before sending a byte.
.sect .text; .sect .rom; .sect .data; .sect .bss
.define _main, endrom, begdata, enddata, begbss, endbss
.extern .avr_putc

.sect .text
_main:
	lds r24, begdata
	cpi r24, 0x41		! 'A'
	brne 2f
	lds r25, begbss
	tst r25
	brne 2f
	! Pulse D9 (PB1) for 10 ms using Timer 1 at F_CPU / 64.
	sbi 0x04, 1
	ldi r24, 0x09
	sts 0x89, r24
	ldi r24, 0xc3		! OCR1A = 2499
	sts 0x88, r24
	ldi r24, 0x02
	out 0x16, r24		! Clear OCF1A before arming.
	sbi 0x05, 1
	ldi r24, 0x0b		! CTC, clk/64
	sts 0x81, r24
1:
	sbis 0x16, 1
	rjmp 1b
	cbi 0x05, 1
	sts 0x81, r1
	ldi r24, 0x41
	rjmp 3f
2:
	ldi r24, 0x45		! 'E'
3:
	call .avr_putc
	ret

.sect .rom
endrom:
.sect .data
begdata:
	.data1 0x41
enddata:
.sect .bss
begbss:
	.space 1
endbss:
