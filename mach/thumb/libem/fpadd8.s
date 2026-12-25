! Add and subtract doubles.
! See fppack8.s for the conventions.

.define .adf8, .sbf8
.extern .unpack8, .pack8, .shr8, .norm8, .nan8, .inf8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.sbf8:
	push	{r4, r5, r6, r7, lr}
	movs	r4, #1
	lsls	r4, r4, #31
	eors	r3, r4
	b	1f
.adf8:
	push	{r4, r5, r6, r7, lr}
1:
	lsls	r4, r1, #1			! the larger one first
	lsls	r5, r3, #1
	cmp	r4, r5
	bhi	2f
	blo	1f
	cmp	r0, r2
	bhs	2f
1:
	movs	r4, r0
	movs	r0, r2
	movs	r2, r4
	movs	r4, r1
	movs	r1, r3
	movs	r3, r4
2:
	movs	r4, r1
	eors	r4, r3
	push	{r1, r4}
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
	beq	6f
	push	{r4, r5, r6}
	subs	r4, r6, r2
	bl	.shr8
	pop	{r4, r5}
	pop	{r2}
	pop	{r3, r6}
	cmp	r6, #0
	bmi	4f
	adds	r0, r0, r4
	adcs	r1, r5
	bcc	3f
	movs	r4, #1
	ands	r4, r0
	lsrs	r0, r0, #1
	orrs	r0, r4
	lsls	r4, r1, #31
	orrs	r0, r4
	lsrs	r1, r1, #1
	movs	r4, #1
	lsls	r4, r4, #31
	orrs	r1, r4
	adds	r2, r2, #1
3:
	bl	.pack8
	pop	{r4, r5, r6, r7, pc}
4:
	subs	r0, r4, r0
	sbcs	r5, r1
	movs	r1, r5
	movs	r4, r0
	orrs	r4, r1
	beq	5f
	bl	.norm8
	b	3b
5:
	pop	{r4, r5, r6, r7, pc}
6:					! infinite or not a number
	pop	{r3, r7}
	lsls	r5, r5, #1
	orrs	r5, r4
	bne	7f
	cmp	r2, r6
	bne	8f
	cmp	r7, #0
	bpl	8f
7:
	bl	.nan8
	pop	{r4, r5, r6, r7, pc}
8:
	bl	.inf8
	pop	{r4, r5, r6, r7, pc}
