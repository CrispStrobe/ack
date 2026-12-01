#
/*
 * VideoCore IV support library for the ACK
 * This file is redistributable under the terms of the 3-clause BSD license.
 */

#include "videocore.h"

! Duplicate an arbitrary-sized block on the stack.
!  Stack: ( block size -- block block )
! The size is a word multiple.

.define .dup
.sect .text
.dup:
	ld r0, 0(sp)		! r0 = size
	add sp, #4		! drop size; sp points at the block
	mov r1, sp		! r1 = source
	sub sp, r0		! allocate the duplicate
	mov r2, sp		! r2 = destination
	mov r3, r0		! r3 = bytes remaining
1:
	ld r4, (r1)
	st r4, (r2)
	add r1, #4
	add r2, #4
	sub r3, #4
	b.ne 1b
	b lr
