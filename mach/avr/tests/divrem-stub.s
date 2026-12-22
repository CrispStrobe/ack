! Freestanding entry for the linked AVR division fixture.
.sect .text; .sect .rom; .sect .data; .sect .bss
.define avr_start, __trap, endrom
.extern _main

.sect .rom
endrom:

.sect .text
avr_start:
	clr r1
	call _main
	rjmp finished

__trap:
	ldi r24, 0xff
	ldi r25, 0xff

finished:
	sts 0x0100, r24
	sts 0x0101, r25
	cli
1:
	rjmp 1b
