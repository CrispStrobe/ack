! Convert between float and double.
! See fppack8.s for the conventions.

.define .cff48, .cff84
.extern .unpack4, .pack4, .nan4, .inf4, .nan8, .inf8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cff48:
	push	{r4, lr}
	movs	r3, r0
	bl	.unpack4
	cmp	r0, #0
	beq	2f
	cmp	r1, #255
	beq	3f
	movs	r2, #224			! 1023 - 127
	lsls	r2, r2, #2
	adds	r2, r2, r1
	subs	r2, r2, #1
	lsls	r2, r2, #20
	lsrs	r1, r0, #11
	lsls	r0, r0, #21
	adds	r1, r1, r2
1:
	lsrs	r3, r3, #31
	lsls	r3, r3, #31
	orrs	r1, r3
	pop	{r4, pc}
2:
	movs	r1, #0
	b	1b
3:
	lsls	r0, r0, #1
	bne	4f
	bl	.inf8
	pop	{r4, pc}
4:
	bl	.nan8
	pop	{r4, pc}
.cff84:
	push	{r4, r5, lr}
	movs	r2, r1
	lsls	r3, r1, #1
	lsrs	r3, r3, #21
	beq	2f				! far too small
	adds	r4, r3, #1
	lsrs	r4, r4, #11
	bne	3f
	movs	r4, #224
	lsls	r4, r4, #2
	subs	r3, r3, r4
	lsls	r1, r1, #11
	movs	r4, #1
	lsls	r4, r4, #31
	orrs	r1, r4
	lsrs	r4, r0, #21
	orrs	r1, r4
	lsls	r0, r0, #11
	beq	1f
	movs	r0, #1
1:
	orrs	r0, r1
	movs	r1, r3
	bl	.pack4
	pop	{r4, r5, pc}
2:
	lsrs	r0, r2, #31
	lsls	r0, r0, #31
	pop	{r4, r5, pc}
3:
	lsls	r1, r1, #12
	orrs	r1, r0
	bne	4f
	bl	.inf4
	pop	{r4, r5, pc}
4:
	bl	.nan4
	pop	{r4, r5, pc}
