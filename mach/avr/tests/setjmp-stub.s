! Test entry for mach/avr/tests/setjmp.c.
!
! mcg puts constants, including the setjmp descriptor, in .data.  This stub
! copies .data's initial bytes from flash (aout2hex -r puts them at endrom)
! to SRAM, as plat/atmega328p/boot.s does.  Link probe-end.o last: it
! defines endrom and enddata.
!
! main's r24:r25 result is stored at SRAM 0x0100 and the stub spins, the
! same exit convention mach/avr/tests/avr-run.mjs uses.

.sect .text; .sect .rom; .sect .data; .sect .bss
.define avr_start, __trap
.extern _main, endrom, enddata

.sect .data
begdata:

.sect .text
avr_start:
	cli
	clr r1
	ldi r30, lo8(endrom)
	ldi r31, hi8(endrom)
	ldi r26, lo8(begdata)
	ldi r27, hi8(begdata)
	ldi r24, lo8(enddata)
	ldi r25, hi8(enddata)
1:
	cp r26, r24
	cpc r27, r25
	breq 4f
	lpm r0, Z+
	st X+, r0
	rjmp 1b
4:
	call _main
	sts 0x0100, r24
	sts 0x0101, r25
2:
	rjmp 2b

! The libem trap entry jumps here instead of halting the simulator.
__trap:
	cli
3:
	rjmp 3b
