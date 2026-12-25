! Convert a signed or unsigned integer to double.
! See fppack8.s for the conventions.

.define .cif48, .cuf48
.extern .norm8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cuf48:
	movs	r3, #0
	b	1f
.cif48:
	movs	r3, r0
	bpl	1f
	negs	r0, r0
1:
	movs	r1, r0
	beq	2f
	push	{r4, lr}
	movs	r0, #0
	movs	r2, #131			! 1023 + 31
	lsls	r2, r2, #3
	adds	r2, r2, #6
	bl	.norm8
	lsls	r0, r1, #21
	lsrs	r1, r1, #11
	subs	r2, r2, #1
	lsls	r2, r2, #20
	adds	r1, r1, r2
	lsrs	r3, r3, #31
	lsls	r3, r3, #31
	orrs	r1, r3
	pop	{r4, pc}
2:
	bx	lr
