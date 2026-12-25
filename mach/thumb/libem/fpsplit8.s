! .fif8: multiply doubles and split the product: integer part on top, fraction.
! .fef8: split a double: exponent on top, fraction from 0.5 up to 1.
! See fppack8.s for the conventions.

.define .fif8, .fef8
.extern .mlf8, .sbf8, .unpack8, .pack8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.fif8:
	push	{r4, r5, r6, r7, lr}
	ldr	r0, [sp, #20]
	ldr	r1, [sp, #24]
	ldr	r2, [sp, #28]
	ldr	r3, [sp, #32]
	bl	.mlf8
	lsrs	r7, r1, #31			! a zero has the sign of the product
	lsls	r7, r7, #31
	lsls	r2, r1, #1
	lsrs	r2, r2, #21
	movs	r3, #255			! 1023
	lsls	r3, r3, #2
	adds	r3, r3, #3
	subs	r2, r2, r3
	bge	1f
	movs	r4, #0
	movs	r5, r7
	b	4f
1:
	movs	r4, r0
	movs	r5, r1
	movs	r3, #52
	subs	r3, r3, r2			! bits of the fraction
	ble	3f
	cmp	r3, #32
	bhs	2f
	lsrs	r4, r3
	lsls	r4, r3
	b	1f
2:
	movs	r4, #0
	subs	r3, #32
	lsrs	r5, r3
	lsls	r5, r3
1:
	movs	r2, r4
	movs	r3, r5
	bl	.sbf8
	orrs	r1, r7
	b	4f
3:					! no fraction; not a number stays that
	lsls	r2, r1, #1
	cmp	r0, #0
	beq	1f
	adds	r2, r2, #1
1:
	movs	r3, #1
	lsls	r3, r3, #21
	negs	r3, r3
	cmp	r2, r3
	bhi	4f
	movs	r0, #0
	movs	r1, r7
4:
	str	r4, [sp, #20]
	str	r5, [sp, #24]
	str	r0, [sp, #28]
	str	r1, [sp, #32]
	pop	{r4, r5, r6, r7, pc}
.fef8:
	sub	sp, #4
	push	{r4, r5, r6, r7, lr}
	ldr	r0, [sp, #24]
	ldr	r1, [sp, #28]
	push	{r1}
	bl	.unpack8
	pop	{r3}
	movs	r4, #0
	cmp	r1, #0
	beq	1f				! 0
	adds	r5, r2, #1
	asrs	r5, r5, #11
	cmp	r5, #1
	beq	1f				! infinite or not a number
	movs	r5, #255			! 1022
	lsls	r5, r5, #2
	adds	r5, r5, #2
	subs	r4, r2, r5
	push	{r4}
	movs	r2, r5
	bl	.pack8
	pop	{r4}
	str	r0, [sp, #24]
	str	r1, [sp, #28]
1:
	str	r4, [sp, #20]
	pop	{r4, r5, r6, r7, pc}
