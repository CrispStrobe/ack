! Multiply r0 by r1, both unsigned, to 64 bits in r1:r0; changes r2-r5.
! See fppack8.s for the conventions.

.define .mull4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.mull4:
	uxth	r2, r0
	lsrs	r3, r0, #16
	uxth	r4, r1
	lsrs	r5, r1, #16
	movs	r0, r2
	muls	r0, r4
	muls	r4, r3
	muls	r3, r5
	muls	r2, r5
	adds	r4, r4, r2
	bcc	1f
	movs	r5, #1
	lsls	r5, r5, #16
	adds	r3, r3, r5
1:
	lsls	r5, r4, #16
	lsrs	r4, r4, #16
	adds	r0, r0, r5
	adcs	r3, r4
	movs	r1, r3
	bx	lr
