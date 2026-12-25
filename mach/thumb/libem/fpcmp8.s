! Compare doubles: -1, 0 or 1; 1 if one is not a number.
! See fppack8.s for the conventions.

.define .cmf8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cmf8:
	push	{r4, r5, r6}
	movs	r6, #1				! anything above this is not a number
	lsls	r6, r6, #21
	negs	r6, r6
	lsls	r4, r1, #1
	cmp	r0, #0
	beq	1f
	adds	r4, r4, #1
1:
	cmp	r4, r6
	bhi	5f
	lsls	r5, r3, #1
	cmp	r2, #0
	beq	1f
	adds	r5, r5, #1
1:
	cmp	r5, r6
	bhi	5f
	orrs	r4, r5
	beq	4f				! 0 and -0
	movs	r4, r1
	eors	r4, r3
	bmi	3f
	cmp	r1, r3
	bne	1f
	cmp	r0, r2
	beq	4f
1:
	bhi	2f
	mvns	r1, r1
2:
3:
	asrs	r0, r1, #31
	movs	r1, #1
	orrs	r0, r1
	pop	{r4, r5, r6}
	bx	lr
4:
	movs	r0, #0
	pop	{r4, r5, r6}
	bx	lr
5:
	movs	r0, #1
	pop	{r4, r5, r6}
	bx	lr
