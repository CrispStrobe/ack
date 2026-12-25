! Divide doubles: one bit of the quotient at a time.
! See fppack8.s for the conventions.

.define .dvf8
.extern .unpack8, .pack8, .isnan8, .nan8, .inf8, .zero8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.dvf8:
	push	{r4, r5, r6, r7, lr}
	movs	r4, r1
	eors	r4, r3
	push	{r4}
	push	{r2, r3}
	bl	.unpack8
	movs	r4, r0
	movs	r5, r1
	movs	r6, r2
	pop	{r0, r1}
	bl	.unpack8
	adds	r7, r6, #1
	asrs	r7, r7, #11
	cmp	r7, #1
	beq	5f
	adds	r7, r2, #1
	asrs	r7, r7, #11
	cmp	r7, #1
	beq	5f
	cmp	r1, #0
	beq	4f
	cmp	r5, #0
	beq	3f
	subs	r6, r6, r2
	movs	r7, #255			! 1023
	lsls	r7, r7, #2
	adds	r7, r7, #3
	adds	r6, r6, r7
	lsrs	r2, r0, #11
	lsls	r3, r1, #21
	orrs	r2, r3
	lsrs	r3, r1, #11
	lsrs	r0, r4, #11
	lsls	r1, r5, #21
	orrs	r0, r1
	lsrs	r1, r5, #11
	cmp	r1, r3
	bhi	2f
	blo	1f
	cmp	r0, r2
	bhs	2f
1:
	adds	r0, r0, r0
	adcs	r1, r1
	subs	r6, r6, #1
2:
	push	{r6}
	movs	r4, #0
	movs	r6, #23
	bl	bits
	movs	r5, r4
	movs	r6, #32
	bl	bits
	orrs	r0, r1
	beq	1f
	movs	r0, #1
1:
	lsls	r2, r4, #9
	orrs	r0, r2
	lsrs	r4, r4, #23
	lsls	r1, r5, #9
	orrs	r1, r4
	pop	{r2, r3}
	bl	.pack8
	pop	{r4, r5, r6, r7, pc}
4:					! divided by 0
	cmp	r5, #0
	beq	6f
7:
	pop	{r3}
	bl	.inf8
	pop	{r4, r5, r6, r7, pc}
3:
	pop	{r3}
	bl	.zero8
	pop	{r4, r5, r6, r7, pc}
5:					! infinite or not a number
	bl	.isnan8
	bne	6f
	mov	r12, r2
	movs	r0, r4
	movs	r1, r5
	movs	r2, r6
	bl	.isnan8
	bne	6f
	cmp	r12, r6
	beq	6f				! both infinite
	adds	r7, r6, #1
	asrs	r7, r7, #11
	cmp	r7, #1
	beq	7b
	b	3b
6:
	pop	{r3}
	bl	.nan8
	pop	{r4, r5, r6, r7, pc}

! r6 more bits of r1:r0 / r3:r2 in r4
bits:
	subs	r0, r0, r2
	sbcs	r1, r3
	bcc	1f
	adcs	r4, r4
	adds	r0, r0, r0
	adcs	r1, r1
	subs	r6, r6, #1
	bne	bits
	bx	lr
1:
	adds	r0, r0, r2
	adcs	r1, r3
	lsls	r4, r4, #1
	adds	r0, r0, r0
	adcs	r1, r1
	subs	r6, r6, #1
	bne	bits
	bx	lr
