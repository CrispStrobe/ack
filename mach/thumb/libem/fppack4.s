! Take floats apart and put them together.
! See fppack8.s for the conventions.

.define .unpack4, .pack4, .shr4, .nan4, .inf4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

! r0 -> fraction r0, exponent r1; changes r2
.unpack4:
	lsls	r1, r0, #1
	lsrs	r1, r1, #24
	beq	1f
	lsls	r0, r0, #8
	movs	r2, #1
	lsls	r2, r2, #31
	orrs	r0, r2
	bx	lr
1:
	lsls	r0, r0, #8
	beq	3f
	movs	r1, #1
2:
	subs	r1, r1, #1
	lsls	r0, r0, #1
	bpl	2b
3:
	bx	lr

! fraction r0, exponent r1, sign r2 -> r0; changes r1-r5
.pack4:
	cmp	r1, #0
	bgt	1f
	movs	r3, #1
	subs	r3, r3, r1
	mov	r1, lr
	bl	.shr4
	mov	lr, r1
	movs	r1, #1
1:
	cmp	r1, #255
	bge	.inf4
	lsls	r3, r0, #24
	lsrs	r0, r0, #8
	subs	r1, r1, #1
	lsls	r1, r1, #23
	adds	r0, r0, r1
	lsrs	r2, r2, #31
	lsls	r2, r2, #31
	orrs	r0, r2
	movs	r1, #1
	lsls	r1, r1, #31
	cmp	r3, r1
	blo	3f
	bhi	2f
	lsls	r1, r0, #31
	beq	3f
2:
	adds	r0, r0, #1
3:
	bx	lr

! infinite, with the sign of r2
.inf4:
	lsrs	r0, r2, #31
	lsls	r0, r0, #8
	adds	r0, #255
	lsls	r0, r0, #23
	bx	lr

.nan4:
	movs	r0, #255
	lsls	r0, r0, #1
	adds	r0, r0, #1
	lsls	r0, r0, #22
	bx	lr

! shift r0 to the right by r3 >= 0; changes r4, r5
.shr4:
	cmp	r3, #32
	bhs	1f
	movs	r4, r0
	lsrs	r0, r3
	movs	r5, r0
	lsls	r5, r3
	cmp	r5, r4
	beq	2f
	movs	r4, #1
	orrs	r0, r4
	bx	lr
1:
	cmp	r0, #0
	beq	2f
	movs	r0, #1
2:
	bx	lr
