! Add and subtract floats.
! See fppack8.s for the conventions.

.define .adf4, .sbf4
.extern .unpack4, .pack4, .shr4, .nan4, .inf4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.sbf4:
	push	{r4, r5, r6, r7, lr}
	movs	r2, #1
	lsls	r2, r2, #31
	eors	r1, r2
	b	1f
.adf4:
	push	{r4, r5, r6, r7, lr}
1:
	lsls	r2, r0, #1			! the larger one first
	lsls	r3, r1, #1
	cmp	r2, r3
	bhs	1f
	movs	r2, r0
	movs	r0, r1
	movs	r1, r2
1:
	movs	r6, r0
	movs	r7, r0
	eors	r7, r1
	movs	r4, r1
	bl	.unpack4
	movs	r3, r0
	movs	r5, r1
	movs	r0, r4
	bl	.unpack4
	cmp	r5, #255
	beq	5f
	push	{r3, r5}
	subs	r3, r5, r1
	bl	.shr4
	pop	{r3, r5}
	cmp	r7, #0
	bmi	3f
	adds	r0, r0, r3
	bcc	2f
	movs	r4, #1
	ands	r4, r0
	lsrs	r0, r0, #1
	orrs	r0, r4
	movs	r4, #1
	lsls	r4, r4, #31
	orrs	r0, r4
	adds	r5, r5, #1
2:
	movs	r1, r5
	movs	r2, r6
	bl	.pack4
	pop	{r4, r5, r6, r7, pc}
3:
	subs	r0, r3, r0
	beq	4f
	bmi	2b
1:
	subs	r5, r5, #1
	lsls	r0, r0, #1
	bpl	1b
	b	2b
4:
	pop	{r4, r5, r6, r7, pc}
5:					! infinite or not a number
	lsls	r3, r3, #1
	bne	6f
	cmp	r1, r5
	bne	7f
	cmp	r7, #0
	bpl	7f
6:
	bl	.nan4
	pop	{r4, r5, r6, r7, pc}
7:
	movs	r2, r6
	bl	.inf4
	pop	{r4, r5, r6, r7, pc}
