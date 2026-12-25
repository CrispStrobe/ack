! Convert a signed or unsigned integer to float.
! See fppack8.s for the conventions.

.define .cif44, .cuf44
.extern .pack4

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cuf44:
	movs	r2, #0
	b	1f
.cif44:
	movs	r2, r0
	bpl	1f
	negs	r0, r0
1:
	cmp	r0, #0
	beq	5f
	push	{r4, r5, lr}
	movs	r1, #158			! 127 + 31
	lsrs	r3, r0, #16
	bne	2f
	lsls	r0, r0, #16
	subs	r1, #16
2:
	lsrs	r3, r0, #24
	bne	3f
	lsls	r0, r0, #8
	subs	r1, #8
3:
	cmp	r0, #0
	bmi	4f
1:
	subs	r1, r1, #1
	lsls	r0, r0, #1
	bpl	1b
4:
	bl	.pack4
	pop	{r4, r5, pc}
5:
	bx	lr
