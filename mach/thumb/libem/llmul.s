! Multiply and shift 8-byte integers.
!
! The routines for 8-byte integers (ll*.s) have the first operand in r1:r0 and
! the second one in r3:r2, or the distance of a shift, 0 to 63, in r2. The
! result is in r1:r0. They change r0-r3 and r12.

.define .mli8, .sli8, .sri8, .sru8
.extern .mull4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.mli8:
	push	{r4, r5, lr}
	muls	r1, r2
	muls	r3, r0
	adds	r1, r1, r3
	mov	r12, r1
	movs	r1, r2
	bl	.mull4
	add	r1, r12
	pop	{r4, r5, pc}

.sli8:
	movs	r3, r0
	lsls	r0, r2
	lsls	r1, r2
	subs	r2, #32
	bhs	1f
	negs	r2, r2
	lsrs	r3, r2
	orrs	r1, r3
	bx	lr
1:
	lsls	r3, r2
	movs	r1, r3
	bx	lr

.sri8:
	movs	r3, r1
	asrs	r1, r2
	lsrs	r0, r2
	subs	r2, #32
	bhs	1f
	negs	r2, r2
	lsls	r3, r2
	orrs	r0, r3
	bx	lr
1:
	asrs	r3, r2
	movs	r0, r3
	bx	lr

.sru8:
	movs	r3, r1
	lsrs	r1, r2
	lsrs	r0, r2
	subs	r2, #32
	bhs	1f
	negs	r2, r2
	lsls	r3, r2
	orrs	r0, r3
	bx	lr
1:
	lsrs	r3, r2
	movs	r0, r3
	bx	lr
