! Multiply floats.
! See fppack8.s for the conventions.

.define .mlf4
.extern .unpack4, .pack4, .nan4, .inf4, .mull4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.mlf4:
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
	beq	4f
	adds	r6, r6, r1
	subs	r6, #126
	movs	r1, r5
	bl	.mull4
	cmp	r0, #0
	beq	1f
	movs	r0, #1
1:
	orrs	r0, r1
	bmi	2f
	subs	r6, r6, #1
	lsls	r0, r0, #1
2:
	movs	r1, r6
	movs	r2, r7
	bl	.pack4
	pop	{r4, r5, r6, r7, pc}
4:
	lsrs	r0, r7, #31
	lsls	r0, r0, #31
	pop	{r4, r5, r6, r7, pc}
5:					! infinite or not a number
	cmp	r0, #0
	beq	7f
	cmp	r5, #0
	beq	7f
	cmp	r1, #255
	bne	1f
	lsls	r0, r0, #1
	bne	7f
1:
	cmp	r6, #255
	bne	1f
	lsls	r5, r5, #1
	bne	7f
1:
	movs	r2, r7
	bl	.inf4
	pop	{r4, r5, r6, r7, pc}
7:
	bl	.nan4
	pop	{r4, r5, r6, r7, pc}
