! Test entry for mach/avr/tests/setjmp.c.
!
! The setjmp front end puts the caller's return address in .rom; this
! fixture links that section into SRAM at 0x600 (aout2hex -r also emits
! its two bytes at flash byte address 0x600), and this stub copies the
! descriptor into the data address the generated lds reads.  Loading
! .rom constants is a platform integration task, not part of this test.
!
! main's r24:r25 result is stored at SRAM 0x0100 and the stub spins, the
! same exit convention mach/avr/tests/avr-run.mjs uses.

.sect .text; .sect .rom; .sect .data; .sect .bss
.define _start, endrom, __trap
.extern main

.sect .rom
endrom:

.sect .text
_start:
	cli
	clr r1
	ldi r30, lo8(0x600)
	ldi r31, hi8(0x600)
	ldi r26, lo8(0x600)
	ldi r27, hi8(0x600)
	ldi r24, 2
1:
	lpm r0, Z+
	st X+, r0
	dec r24
	brne 1b
	call main
	sts 0x0100, r24
	sts 0x0101, r25
2:
	rjmp 2b

! The libem trap entry jumps here instead of halting the simulator.
__trap:
	cli
3:
	rjmp 3b
