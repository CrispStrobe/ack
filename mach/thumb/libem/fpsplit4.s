! .fif4: multiply floats and split the product: integer part on top, fraction.
! .fef4: split a float: exponent on top, fraction from 0.5 up to 1.
! See fppack8.s for the conventions.

.define .fif4, .fef4
.extern .mlf4, .sbf4, .unpack4, .pack4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.fif4:
	push	{r4, r5, r6, r7, lr}
	ldr	r0, [sp, #20]
	ldr	r1, [sp, #24]
	bl	.mlf4
	lsrs	r7, r0, #31			! a zero has the sign of the product
	lsls	r7, r7, #31
	lsls	r2, r0, #1
	lsrs	r2, r2, #24
	subs	r2, #127
	bge	1f
	movs	r4, r7
	b	3f
1:
	movs	r4, r0
	movs	r3, #23
	subs	r3, r3, r2			! bits of the fraction
	ble	2f
	lsrs	r4, r3
	lsls	r4, r3
	movs	r1, r4
	bl	.sbf4
	orrs	r0, r7
	b	3f
2:					! no fraction; not a number stays that
	lsls	r2, r0, #1
	movs	r3, #255
	lsls	r3, r3, #24
	cmp	r2, r3
	bhi	3f
	movs	r0, r7
3:
	str	r4, [sp, #20]
	str	r0, [sp, #24]
	pop	{r4, r5, r6, r7, pc}
.fef4:
	sub	sp, #4
	push	{r4, r5, r6, r7, lr}
	ldr	r0, [sp, #24]
	movs	r7, r0
	bl	.unpack4
	movs	r6, #0
	cmp	r0, #0
	beq	1f				! 0
	cmp	r1, #255
	beq	1f				! infinite or not a number
	movs	r6, r1
	subs	r6, #126
	movs	r1, #126
	movs	r2, r7
	bl	.pack4
	str	r0, [sp, #24]
1:
	str	r6, [sp, #20]
	pop	{r4, r5, r6, r7, pc}
