! ATmega328P reset entry for a 16 MHz Uno R3 or classic Nano.
! Use aout2hex -b 0 -r to append the .data image at endrom.
.sect .text; .sect .rom; .sect .data; .sect .bss
.define avr_start, .avr_putc, avr_terminal
.extern _main, endrom, begdata, enddata, begbss, endbss

.sect .text
avr_start:
	cli
	clr r1
	ldi r24, 0x08
	out 0x3e, r24		! SPH
	ldi r24, 0xff
	out 0x3d, r24		! SPL
	ldi r30, lo8(endrom)
	ldi r31, hi8(endrom)
	ldi r26, lo8(begdata)
	ldi r27, hi8(begdata)
	ldi r24, lo8(enddata)
	ldi r25, hi8(enddata)
1:
	cp r26, r24
	cpc r27, r25
	breq 2f
	lpm r0, Z+
	st X+, r0
	rjmp 1b
2:
	ldi r26, lo8(begbss)
	ldi r27, hi8(begbss)
	ldi r24, lo8(endbss)
	ldi r25, hi8(endbss)
3:
	cp r26, r24
	cpc r27, r25
	breq 4f
	st X+, r1
	rjmp 3b
4:
	! UART0, 9600 8N1 with a 16 MHz CPU and normal clock mode.
	sts 0xc0, r1
	sts 0xc5, r1
	ldi r24, 103
	sts 0xc4, r24
	ldi r24, 6
	sts 0xc2, r24
	ldi r24, 8
	sts 0xc1, r24
	call _main
5:
avr_terminal:
	rjmp 5b

! One byte in r24. The reset stage has no interrupts or buffered writes.
.avr_putc:
1:
	lds r18, 0xc0
	sbrs r18, 5
	rjmp 1b
	sts 0xc6, r24
	ret
