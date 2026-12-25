! Divide 8-byte integers. The quotient and the remainder of a division by zero
! are 0. See llmul.s for the conventions.

.define .dvi8, .dvu8, .rmi8, .rmu8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

! r1:r0 / r3:r2 -> quotient r1:r0, remainder r3:r2, all unsigned
divide:
	push	{r4, r5, r6, r7, lr}
	cmp	r3, #0
	bne	5f
	cmp	r2, #0
	beq	8f
	movs	r4, #0			! the divisor has 32 bits
	movs	r6, r1
	movs	r1, #0
	movs	r7, #32
	cmp	r6, r2
	blo	2f			! the high word of the quotient is 0
	movs	r1, r6
	movs	r6, #0
1:					! r6:r1 = remainder and quotient
	adds	r1, r1, r1
	adcs	r6, r6
	bhs	9f
	cmp	r6, r2
	blo	3f
9:
	subs	r6, r6, r2
	adds	r1, r1, #1
3:
	subs	r7, r7, #1
	bne	1b
	movs	r7, #32
2:					! r6:r0
	adds	r0, r0, r0
	adcs	r6, r6
	bhs	9f
	cmp	r6, r2
	blo	3f
9:
	subs	r6, r6, r2
	adds	r0, r0, #1
3:
	subs	r7, r7, #1
	bne	2b
	movs	r2, r6
	pop	{r4, r5, r6, r7, pc}
5:					! the quotient has 32 bits
	movs	r4, r1			! remainder r5:r4
	movs	r5, #0
	movs	r1, #32
6:
	adds	r0, r0, r0
	adcs	r4, r4
	adcs	r5, r5
	movs	r6, r5
	cmp	r4, r2
	sbcs	r6, r3
	blo	7f
	subs	r4, r4, r2
	movs	r5, r6
	adds	r0, r0, #1
7:
	subs	r1, r1, #1
	bne	6b
	movs	r2, r4
	movs	r3, r5
	pop	{r4, r5, r6, r7, pc}
8:
	movs	r0, #0
	movs	r1, #0
	pop	{r4, r5, r6, r7, pc}

! the same for signed operands; the remainder has the sign of the dividend
sdivide:
	push	{r4, r5, r6, lr}
	movs	r6, #0
	movs	r4, r1			! bit 31: the sign of the remainder
	movs	r5, r1
	eors	r5, r3			! and of the quotient
	cmp	r1, #0
	bge	1f
	negs	r0, r0
	sbcs	r6, r1
	movs	r1, r6
	movs	r6, #0
1:
	cmp	r3, #0
	bge	2f
	negs	r2, r2
	sbcs	r6, r3
	movs	r3, r6
	movs	r6, #0
2:
	bl	divide
	cmp	r5, #0
	bge	3f
	negs	r0, r0
	sbcs	r6, r1
	movs	r1, r6
	movs	r6, #0
3:
	cmp	r4, #0
	bge	4f
	negs	r2, r2
	sbcs	r6, r3
	movs	r3, r6
4:
	pop	{r4, r5, r6, pc}

.dvu8:
	push	{r4, lr}
	bl	divide
	pop	{r4, pc}
.dvi8:
	push	{r4, lr}
	bl	sdivide
	pop	{r4, pc}
.rmu8:
	push	{r4, lr}
	bl	divide
	b	1f
.rmi8:
	push	{r4, lr}
	bl	sdivide
1:
	movs	r0, r2
	movs	r1, r3
	pop	{r4, pc}
