! The other side of the range test: an rcall to a module whose code is placed
! 8 KB away (run-tests.py links far-b.s with -b1:0x2000).

	.sect .text
	.define _start
	.define b_func

_start:
	rcall b_func
	ret
