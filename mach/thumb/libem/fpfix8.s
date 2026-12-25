! Convert double to integer: truncate; what does not fit gives the nearest
! integer, and 0 if it is not a number.
! See fppack8.s for the conventions.

.define .cfi84, .cfu84

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cfi84:
	lsls	r2, r1, #1
	lsrs	r2, r2, #21
	movs	r3, #255			! 1023
	lsls	r3, r3, #2
	adds	r3, r3, #3
	subs	r2, r2, r3
	blt	4f
	movs	r3, #31
	subs	r3, r3, r2
	ble	2f
	lsls	r2, r1, #11
	lsrs	r0, r0, #21
	orrs	r0, r2
	movs	r2, #1
	lsls	r2, r2, #31
	orrs	r0, r2
	lsrs	r0, r3
	cmp	r1, #0
	bpl	1f
	negs	r0, r0
1:
	bx	lr
2:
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
	asrs	r0, r1, #31
	mvns	r0, r0
	movs	r2, #1
	lsls	r2, r2, #31
	eors	r0, r2
	bx	lr
.cfu84:
	cmp	r1, #0
	blt	4f
	lsrs	r2, r1, #20
	movs	r3, #255
	lsls	r3, r3, #2
	adds	r3, r3, #3
	subs	r2, r2, r3
	blt	4f
	movs	r3, #31
	subs	r3, r3, r2
	blt	2f
	lsls	r2, r1, #11
	lsrs	r0, r0, #21
	orrs	r0, r2
	movs	r2, #1
	lsls	r2, r2, #31
	orrs	r0, r2
	lsrs	r0, r3
	bx	lr
2:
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
	mvns	r0, r0
	bx	lr
4:
	movs	r0, #0
	bx	lr
