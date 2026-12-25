! Floating point for ARMv6-M: IEEE single and double precision, rounded to the
! nearest, ties to even. Subnormal numbers, infinities and quiet NaNs work;
! nothing traps.
! 
! The first operand is in r0, or r1:r0 for a double; the second one in r1, or
! r3:r2. The result is in r0, or r1:r0. The routines change r0-r3 and r12.
! Only .fif and .fef have their operands and results on the stack.
! 
! Inside, a number is a fraction with its first bit at the top (r1:r0, or r0 for
! a float), a biased exponent that may be below 1, and a sign in bit 31. The
! last bit of a fraction also says whether bits below it were lost. Zero has
! the fraction 0; the exponent 2047 (255) means infinite or not a number.

.define .unpack8, .pack8, .shr8, .norm8, .isnan8, .nan8, .inf8, .zero8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

! r1:r0 -> fraction r1:r0, exponent r2; changes r3
.unpack8:
	lsls	r2, r1, #1
	lsrs	r2, r2, #21
	lsls	r1, r1, #11
	lsrs	r3, r0, #21
	orrs	r1, r3
	lsls	r0, r0, #11
	cmp	r2, #0
	beq	1f
	movs	r3, #1
	lsls	r3, r3, #31
	orrs	r1, r3
	bx	lr
1:
	movs	r3, r0
	orrs	r3, r1
	beq	3f
	movs	r2, #1
2:
	subs	r2, r2, #1
	adds	r0, r0, r0
	adcs	r1, r1
	bpl	2b
3:
	bx	lr

! fraction r1:r0, exponent r2, sign r3 -> r1:r0; changes r2-r7
.pack8:
	cmp	r2, #0
	bgt	1f
	movs	r4, #1
	subs	r4, r4, r2
	mov	r5, lr
	push	{r5}
	bl	.shr8
	pop	{r5}
	mov	lr, r5
	movs	r2, #1
1:
	adds	r5, r2, #1
	lsrs	r5, r5, #11
	bne	.inf8
	lsls	r4, r0, #21
	lsrs	r0, r0, #11
	lsls	r5, r1, #21
	orrs	r0, r5
	lsrs	r1, r1, #11
	subs	r2, r2, #1
	lsls	r2, r2, #20
	adds	r1, r1, r2
	lsrs	r3, r3, #31
	lsls	r3, r3, #31
	orrs	r1, r3
	movs	r5, #1
	lsls	r5, r5, #31
	cmp	r4, r5
	blo	3f
	bhi	2f
	lsls	r5, r0, #31
	beq	3f
2:
	movs	r5, #0
	adds	r0, r0, #1
	adcs	r1, r5
3:
	bx	lr

! infinite, with the sign of r3
.inf8:
	movs	r0, #0
	lsrs	r1, r3, #31
	lsls	r1, r1, #11
	movs	r3, #255
	lsls	r3, r3, #3
	adds	r3, r3, #7
	orrs	r1, r3
	lsls	r1, r1, #20
	bx	lr

! zero, with the sign of r3
.zero8:
	movs	r0, #0
	lsrs	r1, r3, #31
	lsls	r1, r1, #31
	bx	lr

.nan8:
	movs	r0, #0
	movs	r1, #255
	lsls	r1, r1, #4
	adds	r1, #15
	lsls	r1, r1, #19
	bx	lr

! r3 and the flags are not 0 if the unpacked number is not a number;
! changes r7
.isnan8:
	movs	r3, #0
	adds	r7, r2, #1
	asrs	r7, r7, #11
	cmp	r7, #1
	bne	1f
	lsls	r3, r1, #1
	orrs	r3, r0
1:
	cmp	r3, #0
	bx	lr

! shift r1:r0 to the right by r4 >= 0; changes r4-r7
.shr8:
	movs	r6, #0
	cmp	r4, #32
	blo	1f
	movs	r6, r0
	movs	r0, r1
	movs	r1, #0
	subs	r4, #32
	cmp	r4, #32
	blo	1f
	orrs	r6, r0
	movs	r0, #0
	b	2f
1:
	movs	r5, #32
	subs	r5, r5, r4
	movs	r7, r0
	lsls	r7, r5
	orrs	r6, r7
	lsrs	r0, r4
	movs	r7, r1
	lsls	r7, r5
	orrs	r0, r7
	lsrs	r1, r4
2:
	cmp	r6, #0
	beq	3f
	movs	r6, #1
	orrs	r0, r6
3:
	bx	lr

! shift r1:r0, not 0, to the left until its first bit is at the top and lower
! the exponent r2; changes r4
.norm8:
	cmp	r1, #0
	bne	1f
	movs	r1, r0
	movs	r0, #0
	subs	r2, #32
1:
	lsrs	r4, r1, #16
	bne	2f
	lsls	r1, r1, #16
	lsrs	r4, r0, #16
	orrs	r1, r4
	lsls	r0, r0, #16
	subs	r2, #16
2:
	lsrs	r4, r1, #24
	bne	3f
	lsls	r1, r1, #8
	lsrs	r4, r0, #24
	orrs	r1, r4
	lsls	r0, r0, #8
	subs	r2, #8
3:
	cmp	r1, #0
	bmi	5f
4:
	subs	r2, r2, #1
	adds	r0, r0, r0
	adcs	r1, r1
	bpl	4b
5:
	bx	lr
