! Divide floats: one bit of the quotient at a time.
! See fppack8.s for the conventions.

.define .dvf4
.extern .unpack4, .pack4, .nan4, .inf4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.dvf4:
	push	{r4, r5, r6, r7, lr}
	movs	r7, r0
	eors	r7, r1
	movs	r4, r1
	bl	.unpack4
	movs	r5, r0
	movs	r6, r1
	movs	r0, r4
	bl	.unpack4
	cmp	r6, #255
	beq	5f
	cmp	r1, #255
	beq	5f
	cmp	r0, #0
	beq	4f
	cmp	r5, #0
	beq	3f
	subs	r6, r6, r1
	adds	r6, #127
	lsrs	r1, r0, #8
	lsrs	r0, r5, #8
	cmp	r0, r1
	bhs	1f
	lsls	r0, r0, #1
	subs	r6, r6, #1
1:
	movs	r3, #0
	movs	r4, #26
1:
	cmp	r0, r1
	blo	2f
	subs	r0, r0, r1
2:
	adcs	r3, r3
	lsls	r0, r0, #1
	subs	r4, r4, #1
	bne	1b
	cmp	r0, #0
	beq	1f
	movs	r0, #1
1:
	lsls	r3, r3, #6
	orrs	r0, r3
	movs	r1, r6
	movs	r2, r7
	bl	.pack4
	pop	{r4, r5, r6, r7, pc}
4:					! divided by 0
	cmp	r5, #0
	beq	7f
6:
	movs	r2, r7
	bl	.inf4
	pop	{r4, r5, r6, r7, pc}
3:
	lsrs	r0, r7, #31
	lsls	r0, r0, #31
	pop	{r4, r5, r6, r7, pc}
5:					! infinite or not a number
	cmp	r1, r6
	beq	7f
	cmp	r6, #255
	bne	1f
	lsls	r5, r5, #1
	bne	7f
	b	6b
1:
	lsls	r0, r0, #1
	beq	3b
7:
	bl	.nan4
	pop	{r4, r5, r6, r7, pc}
