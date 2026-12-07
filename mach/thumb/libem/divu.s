! * Integer divide and modulo helpers for the Thumb backend, written for the
! * ACK Thumb assembler (mach/thumb/as).
! *
! * ABI used by mach/thumb/mcg/table: the operands arrive in r0 (left) and r1
! * (right), the result is returned in r0.  The helpers may clobber r0-r3; the
! * code generator marks every call `corrupted(volatile)`, so no live value is
! * kept there.  r4 is callee-saved, so it is pushed and popped when used.
! *
! * ARMv6-M has no UDIV/SDIV, so this is the classic shift-and-subtract
! * division: 32 times, shift the top dividend bit into the carry, shift the
! * remainder left with that bit, compare/subtract the divisor, and collect the
! * quotient bit in the low end of the dividend register (which is shifted up
! * by one every iteration and so ends up in place).
!

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

! unsigned divide: r0 / r1 -> quotient in r0
.define .dvu4
.dvu4:
	cmp	r1, #0
	beq	9f
	movs	r2, #0			! remainder
	movs	r3, #32			! bit counter
1:
	lsls	r0, r0, #1		! top bit of the dividend -> carry
	adcs	r2, r2		! remainder = remainder*2 + carry
	cmp	r2, r1
	blo	2f
	subs	r2, r2, r1
	adds	r0, r0, #1		! quotient bit
2:
	subs	r3, r3, #1
	bne	1b
	bx	lr			! quotient is in r0
9:
	movs	r0, #0
	bx	lr

! unsigned modulo: r0 % r1 -> r0
.define .rmu4
.rmu4:
	cmp	r1, #0
	beq	9f
	movs	r2, #0
	movs	r3, #32
1:
	lsls	r0, r0, #1
	adcs	r2, r2
	cmp	r2, r1
	blo	2f
	subs	r2, r2, r1
	adds	r0, r0, #1
2:
	subs	r3, r3, #1
	bne	1b
	movs	r0, r2			! the remainder
	bx	lr
9:
	movs	r0, #0
	bx	lr

! signed divide: r0 / r1 -> r0, truncating towards zero
.define .dvi4
.dvi4:
	push	{r4, lr}
	movs	r4, r0
	eors	r4, r1		! bit 31 = sign of the result
	cmp	r0, #0
	bge	1f
	rsbs	r0, r0, #0
1:
	cmp	r1, #0
	bge	2f
	rsbs	r1, r1, #0
2:
	bl	.dvu4
	cmp	r4, #0
	bge	3f
	rsbs	r0, r0, #0
3:
	pop	{r4, pc}

! signed modulo: r0 % r1 -> r0, with the sign of the dividend
.define .rmi4
.rmi4:
	push	{r4, lr}
	movs	r4, r0			! bit 31 = sign of the dividend
	cmp	r0, #0
	bge	1f
	rsbs	r0, r0, #0
1:
	cmp	r1, #0
	bge	2f
	rsbs	r1, r1, #0
2:
	bl	.rmu4
	cmp	r4, #0
	bge	3f
	rsbs	r0, r0, #0
3:
	pop	{r4, pc}
