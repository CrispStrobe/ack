! Module A of the two-module link test (M2, see run-tests.py).
!
! Every relocation kind crosses a module boundary here: rcall to a local
! label, call/jmp to a name in B, lo8/hi8 of a data object in B, pm_lo8/pm_hi8
! of a function in B, and lds/sts of B's data.

	.sect .text
	.define _start
	.define b_func
	.define counter
	.define msg
	.define b_near

_start:
	ldi r24, lo8(msg)
	ldi r25, hi8(msg)
	ldi r16, pm_lo8(b_func)
	ldi r17, pm_hi8(b_func)
	rcall anear
	rcall b_near
	breq b_near
	call b_func
	jmp b_func
	lds r24, counter
	sts counter, r24
	rjmp adone
adone:
	ret

anear:
	ldi r18, lo8(0x1234)
	ret

	.sect .data
	.define a_data
a_data:
	.data2 0x0102
	.data2 0x0304
