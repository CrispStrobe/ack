! A conditional branch has a 7-bit word offset: at most 128 bytes back and
! 126 bytes forward.  `as' must refuse this one.

	.sect .text
_start:
	breq far
	.space 300
far:
	ret
