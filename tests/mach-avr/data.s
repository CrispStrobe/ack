! The lo8/hi8/pm_lo8/pm_hi8 immediates and the data directives, for
! comparison with GNU avr-as (see run-tests.py).  `.text' is at 0 and
! `.data' at 0x100 on both sides, so lo8(buf) is 0x00 and hi8(buf) is 0x01.

	.sect .text
_start:
	ldi r24, lo8(buf)
	ldi r25, hi8(buf)
	ldi r16, lo8(buf+3)
	ldi r17, hi8(buf+3)
	ldi r16, lo8(main)
	ldi r17, hi8(main)
	ldi r18, pm_lo8(main)
	ldi r19, pm_hi8(main)
	ldi r20, lo8(0x1234)
	ldi r21, hi8(0x1234)
	ldi r22, lo8(-1)
	ldi r23, hi8(0x100)
	lds r24, buf
	lds r25, buf+2
	sts buf, r24
	sts buf+2, r25
	rjmp main
main:
	ret

! code word addresses in a data word (an icall table, for instance)
	.sect .data
table:
	.data2 pm(main)
	.data2 pm(_start)
buf:
	.data1 0x12
	.data1 0x34
	.data2 0x5678
	.data4 0x11223344
	.data1 lo8(main)
	.data1 hi8(main)
	.asciz "abc"
	.space 2
