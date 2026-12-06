! Module B of the two-module link test: the other side of every relocation
! kind module A uses, plus its own references back.

	.sect .text
	.define b_func
	.define a_data
	.define msg
	.define counter
	.define b_near

b_func:
	ldi r24, lo8(a_data)
	ldi r25, hi8(a_data)
	call b_local
	ret

b_near:
	ret

b_local:
	rjmp b_end
b_end:
	ret

	.sect .data
	.define msg
	.define counter
msg:
	.asciz "hi"
counter:
	.data2 0x7777
