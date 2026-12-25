! Compare floats: -1, 0 or 1; 1 if one is not a number.
! See fppack8.s for the conventions.

.define .cmf4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cmf4:
	movs	r3, #255
	lsls	r3, r3, #24
	lsls	r2, r0, #1
	cmp	r2, r3
	bhi	5f
	lsls	r2, r1, #1
	cmp	r2, r3
	bhi	5f
	lsls	r3, r0, #1
	orrs	r2, r3
	beq	4f				! 0 and -0
	movs	r2, r0
	eors	r2, r1
	bmi	2f
	cmp	r0, r1
	beq	4f
	bhi	2f
	mvns	r0, r0
2:
	asrs	r0, r0, #31
	movs	r1, #1
	orrs	r0, r1
	bx	lr
4:
	movs	r0, #0
	bx	lr
5:
	movs	r0, #1
	bx	lr
