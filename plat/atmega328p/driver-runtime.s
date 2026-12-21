! Minimal C-callable UART entry for the experimental ATmega328P driver path.
!
! boot.s owns the USART0 initialization and the byte-at-a-time _avr_putc
! routine.  The C front end passes a 16-bit int argument on the EM stack at
! SP+3; load the low byte into r24 and tail-call the existing routine.
! __trap is the libem trap sink; the prototype stops rather than returning.
.sect .text; .sect .rom; .sect .data; .sect .bss
.define avr_putc, __trap
.extern _avr_putc

.sect .text
avr_putc:
	in r30, 0x3d
	in r31, 0x3e
	ldd r24, Z+3
	jmp _avr_putc

__trap:
	cli
1:
	rjmp 1b
