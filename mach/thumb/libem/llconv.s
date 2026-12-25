! Convert between 8-byte integers and floating point. What does not fit in an
! integer gives the nearest one, and 0 if it is not a number.
! See fppack8.s and llmul.s for the conventions.

.define .cif88, .cuf88, .cif84, .cuf84, .cfi88, .cfu88, .cfi48, .cfu48
.extern .norm8, .pack8, .cff84, .cff48, .sru8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cuf88:
	push	{r4, r5, r6, r7, lr}
	movs	r3, #0
	b	1f
.cif88:
	push	{r4, r5, r6, r7, lr}
	movs	r3, r1
	bpl	1f
	movs	r4, #0
	negs	r0, r0
	sbcs	r4, r1
	movs	r1, r4
1:
	movs	r2, r0
	orrs	r2, r1
	beq	2f
	movs	r2, #67			! 1023 + 63
	lsls	r2, r2, #4
	adds	r2, #14
	bl	.norm8
	bl	.pack8
2:
	pop	{r4, r5, r6, r7, pc}

! To float: a double holds every number of 53 bits. Of a longer one the last
! eleven bits only say whether they were all 0, so nothing is rounded twice.
.cuf84:
	push	{r4, lr}
	lsrs	r2, r1, #21
	beq	1f
	bl	sticky
1:
	bl	.cuf88
	bl	.cff84
	pop	{r4, pc}
.cif84:
	push	{r4, lr}
	asrs	r2, r1, #31
	eors	r2, r1
	lsrs	r2, r2, #21
	beq	1f
	bl	sticky
1:
	bl	.cif88
	bl	.cff84
	pop	{r4, pc}

! bit 11 of r0 is set if one of the bits below it is, and those become 0
sticky:
	lsls	r2, r0, #21
	beq	1f
	movs	r2, #1
	lsls	r2, r2, #11
	orrs	r0, r2
1:
	lsrs	r0, r0, #11
	lsls	r0, r0, #11
	bx	lr

.cfi48:
	push	{r4, lr}
	bl	.cff48
	bl	.cfi88
	pop	{r4, pc}
.cfu48:
	push	{r4, lr}
	bl	.cff48
	bl	.cfu88
	pop	{r4, pc}

.cfu88:
	push	{r4, r5, lr}
	movs	r4, #0
	cmp	r1, #0
	blt	5f
	b	1f
.cfi88:
	push	{r4, r5, lr}
	movs	r4, #1			! bits for the sign
1:
	movs	r5, r1
	lsls	r2, r1, #1
	lsrs	r2, r2, #21
	movs	r3, #67			! 1023 + 63
	lsls	r3, r3, #4
	adds	r3, #14
	subs	r2, r3, r2		! shift the first bit from the top
	cmp	r2, #64
	bge	5f
	cmp	r2, r4
	blt	3f
	lsls	r1, r1, #11
	lsrs	r3, r0, #21
	orrs	r1, r3
	movs	r3, #1
	lsls	r3, r3, #31
	orrs	r1, r3
	lsls	r0, r0, #11
	bl	.sru8
	cmp	r5, #0
	bge	2f
	movs	r2, #0
	negs	r0, r0
	sbcs	r2, r1
	movs	r1, r2
2:
	pop	{r4, r5, pc}
3:					! too large, or not a number
	lsls	r2, r1, #1
	cmp	r0, #0
	beq	4f
	adds	r2, r2, #1
4:
	movs	r3, #1
	lsls	r3, r3, #21
	negs	r3, r3
	cmp	r2, r3
	bhi	5f
	asrs	r0, r5, #31
	mvns	r0, r0
	movs	r1, r0
	lsls	r4, r4, #31
	eors	r1, r4
	pop	{r4, r5, pc}
5:
	movs	r0, #0
	movs	r1, #0
	pop	{r4, r5, pc}
