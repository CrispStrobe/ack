! Out-of-range BL test, module A: calls _f, which module B places far away.
!
! Linked with `led -b1:0x04000000` (module B's .rom is section 1 at 64 MB),
! the displacement is outside the 24-bit field of a Thumb BL and led must
! refuse the link instead of writing a truncated offset.

.sect .text
.sect .rom
.sect .data
.sect .bss

.extern _f

.sect .text
_main:
	bl	_f
	bx	lr
