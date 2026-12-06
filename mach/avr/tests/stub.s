/* Test stub for the mach/avr skeleton: no ACK platform exists yet, so this
 * plays the part of plat/atmega328p's boot code.
 *
 * It calls main, stores the avr-gcc return pair r24:r25 at SRAM 0x0100, and
 * spins on a self-jump, which the avr8js runner uses as the exit condition.
 * Assembled by GNU as (oracle), not by ACK. */

	.section .text
	.global _start
_start:
	call main
	sts 0x0100, r24
	sts 0x0101, r25
	cli
1:	rjmp 1b
