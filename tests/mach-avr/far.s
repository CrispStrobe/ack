! A branch that cannot reach its target: `rjmp' has a 12-bit word offset, so
! 4096 bytes (2048 words) is the limit in each direction.  `as' must refuse
! this, not silently truncate the offset.

	.sect .text
_start:
	rjmp far
	.space 4100
far:
	ret
