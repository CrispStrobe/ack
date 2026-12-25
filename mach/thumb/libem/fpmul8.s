! Multiply doubles.
! See fppack8.s for the conventions.

.define .mlf8
.extern .unpack8, .pack8, .isnan8, .nan8, .inf8, .zero8, .mull4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.mlf8:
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
	beq	4f
	adds	r2, r2, r6
	push	{r2}
	push	{r0, r1, r4, r5}
	movs	r1, r4
	bl	.mull4
	mov	r12, r0
	movs	r6, r1
	ldr	r0, [sp, #8]
	ldr	r1, [sp, #4]
	bl	.mull4
	movs	r7, #0
	adds	r6, r6, r0
	adcs	r7, r1
	ldr	r0, [sp, #12]
	ldr	r1, [sp, #0]
	bl	.mull4
	movs	r2, #0
	adds	r6, r6, r0
	adcs	r7, r1
	adcs	r2, r2
	str	r2, [sp, #0]
	ldr	r0, [sp, #12]
	ldr	r1, [sp, #4]
	bl	.mull4
	ldr	r2, [sp, #0]
	adds	r0, r0, r7
	adcs	r1, r2
	mov	r3, r12
	orrs	r3, r6
	beq	1f
	movs	r3, #1
	orrs	r0, r3
1:
	add	sp, #16
	pop	{r2, r3}
	movs	r4, #255			! 1022
	lsls	r4, r4, #2
	adds	r4, r4, #2
	subs	r2, r2, r4
	cmp	r1, #0
	bmi	2f
	subs	r2, r2, #1
	adds	r0, r0, r0
	adcs	r1, r1
2:
	bl	.pack8
	pop	{r4, r5, r6, r7, pc}
4:
	pop	{r3}
	bl	.zero8
	pop	{r4, r5, r6, r7, pc}
5:					! infinite or not a number
	cmp	r1, #0
	beq	6f
	cmp	r5, #0
	beq	6f
	bl	.isnan8
	bne	6f
	movs	r0, r4
	movs	r1, r5
	movs	r2, r6
	bl	.isnan8
	bne	6f
	pop	{r3}
	bl	.inf8
	pop	{r4, r5, r6, r7, pc}
6:
	pop	{r3}
	bl	.nan8
	pop	{r4, r5, r6, r7, pc}
