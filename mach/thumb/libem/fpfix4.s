! Convert float to integer: truncate; what does not fit gives the nearest
! integer, and 0 if it is not a number.
! See fppack8.s for the conventions.

.define .cfi44, .cfu44

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cfi44:
	movs	r1, r0
	lsls	r2, r0, #1
	lsrs	r2, r2, #24
	subs	r2, #127
	blt	4f
	movs	r3, #31
	subs	r3, r3, r2
	ble	2f
	lsls	r0, r0, #8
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
	movs	r3, #255
	lsls	r3, r3, #24
	cmp	r2, r3
	bhi	4f
	asrs	r0, r1, #31
	mvns	r0, r0
	movs	r2, #1
	lsls	r2, r2, #31
	eors	r0, r2
	bx	lr
.cfu44:
	cmp	r0, #0
	blt	4f
	lsrs	r2, r0, #23
	subs	r2, #127
	blt	4f
	movs	r3, #31
	subs	r3, r3, r2
	blt	2f
	lsls	r0, r0, #8
	movs	r2, #1
	lsls	r2, r2, #31
	orrs	r0, r2
	lsrs	r0, r3
	bx	lr
2:
	lsls	r2, r0, #1
	movs	r3, #255
	lsls	r3, r3, #24
	cmp	r2, r3
	bhi	4f
	movs	r0, #0
	mvns	r0, r0
	bx	lr
4:
	movs	r0, #0
	bx	lr
