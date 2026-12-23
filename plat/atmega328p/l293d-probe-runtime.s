.sect .text; .sect .rom; .sect .data; .sect .bss
.define _motorok, _motorerror, __trap, avr_probe_init
.extern .avr_putc, _crisp_atmega328p_circuit_init
.sect .text
avr_probe_init:
	jmp _crisp_atmega328p_circuit_init
_motorok:
	ldi r30, lo8(ok)
	ldi r31, hi8(ok)
	rjmp report
_motorerror:
	ldi r30, lo8(error)
	ldi r31, hi8(error)
report:
	lpm r24, Z+
	tst r24
	breq 1f
	call .avr_putc
	rjmp report
1:	ret
__trap:
	rcall _motorerror
2:	rjmp 2b
.sect .rom
ok:
	.asciz "MOTOR OK\n"
error:
	.asciz "MOTOR ERROR\n"
