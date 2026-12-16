.sect .text; .sect .rom; .sect .data; .sect .bss
.define motorok, motorerror, __trap, avr_probe_init
.extern _avr_putc, crisp_atmega328p_circuit_init
.sect .text
avr_probe_init:
	jmp crisp_atmega328p_circuit_init
motorok:
	ldi r30, lo8(ok)
	ldi r31, hi8(ok)
	rjmp report
motorerror:
	ldi r30, lo8(error)
	ldi r31, hi8(error)
report:
	lpm r24, Z+
	tst r24
	breq 1f
	call _avr_putc
	rjmp report
1:	ret
__trap:
	rcall motorerror
2:	rjmp 2b
.sect .rom
ok:
	.asciz "MOTOR OK\n"
error:
	.asciz "MOTOR ERROR\n"
