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
.extern .dus
.sect .text
.dup:
	! Both public spellings share the already checked byte-copy helper.
	! Its zero-length guard also prevents wrapping the loop counter.
	b .dus
