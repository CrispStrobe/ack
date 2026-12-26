.define .adf4, .adf8, .sbf4, .sbf8, .mlf4, .mlf8, .dvf4, .dvf8
.define .ngf4, .ngf8, .fif4, .fif8, .fef4, .fef8
.define .cif4, .cif8, .cuf4, .cuf8, .cif64, .cif64f, .cfi64, .cuf64, .cuf64f, .cfu64, .cfi, .cfu, .cff4, .cff8
.define .cmf4, .cmf8
.define .cmf4u, .cmf8u
.define ___ack_cmf4u, ___ack_cmf8u
.sect .text
.sect .rom
.sect .data
.sect .bss

!	$Id$

!	Implement interface to floating point package for M68881

	.sect .rom
	.sect .text
.adf4:
	move.l	(sp)+,a0
	fmove.s (sp),fp0
	fadd.s	(4,sp),fp0
	fmove.s	fp0,(4,sp)
	jmp	(a0)

.adf8:
	move.l	(sp)+,a0
	fmove.d (sp),fp0
	fadd.d	(8,sp),fp0
	fmove.d	fp0,(8,sp)
	jmp	(a0)

.sbf4:
	move.l	(sp)+,a0
	fmove.s (sp),fp0
	fmove.s	(4,sp),fp1
	fsub	fp0,fp1
	fmove.s	fp1,(4,sp)
	jmp	(a0)

.sbf8:
	move.l	(sp)+,a0
	fmove.d (sp),fp0
	fmove.d	(8,sp),fp1
	fsub	fp0,fp1
	fmove.d	fp1,(8,sp)
	jmp	(a0)

.mlf4:
	move.l	(sp)+,a0
	fmove.s (sp),fp0
	fmul.s	(4,sp),fp0
	fmove.s	fp0,(4,sp)
	jmp	(a0)

.mlf8:
	move.l	(sp)+,a0
	fmove.d (sp),fp0
	fmul.d	(8,sp),fp0
	fmove.d	fp0,(8,sp)
	jmp	(a0)

.dvf4:
	move.l	(sp)+,a0
	fmove.s (sp),fp0
	fmove.s	(4,sp),fp1
	fdiv	fp0,fp1
	fmove.s	fp1,(4,sp)
	jmp	(a0)

.dvf8:
	move.l	(sp)+,a0
	fmove.d (sp),fp0
	fmove.d	(8,sp),fp1
	fdiv	fp0,fp1
	fmove.d	fp1,(8,sp)
	jmp	(a0)

.ngf4:
	fmove.s	(4,sp),fp0
	fneg	fp0
	fmove.s	fp0,(4,sp)
	rts

.ngf8:
	fmove.d	(4,sp),fp0
	fneg	fp0
	fmove.d	fp0,(4,sp)
	rts

.fif4:
	move.l	(sp)+,a0
	move.l	(sp),a1
	fmove.s	(4,sp),fp0
	fmove.s	(8,sp),fp1
	fmul	fp0,fp1
	fintrz	fp1,fp0
	fsub	fp0,fp1
	fmove.s	fp1,(4,a1)
	fmove.s	fp0,(a1)
	jmp	(a0)

.fif8:
	move.l	(sp)+,a0
	move.l	(sp),a1
	fmove.d	(4,sp),fp0
	fmove.d	(12,sp),fp1
	fmul	fp0,fp1
	fintrz	fp1,fp0
	fsub	fp0,fp1
	fmove.d	fp1,(8,a1)
	fmove.d	fp0,(a1)
	jmp	(a0)

.fef4:
	move.l	(sp)+,a0
	move.l	(sp),a1
	fmove.s	(4,sp),fp0
	fgetexp	fp0,fp1
	fmove.l	fpsr,d0
	and.l	#0x2000,d0	! set if Infinity
	beq	1f
	move.l	#129,(a1)
	fmove.s	(4,sp),fp0
	fblt	2f
	move.l	#0x3f000000,(4,a1)
	jmp	(a0)
2:
	move.l	#0xbf000000,(4,a1)
	jmp	(a0)
1:
	fmove.l	fp1,d0
	add.l	#1,d0
	fgetman	fp0
	fbne	1f
	clr.l	d0
	bra	2f
1:
	fmove.l	#2,fp1
	fdiv	fp1,fp0
2:
	fmove.s	fp0,(4,a1)
	move.l	d0,(a1)
	jmp	(a0)

.fef8:
	move.l	(sp)+,a0
	move.l	(sp),a1
	fmove.d	(4,sp),fp0
	fgetexp	fp0,fp1
	fmove.l	fpsr,d0
	and.l	#0x2000,d0	! set if Infinity
	beq	1f
	move.l	#1025,(a1)
	fmove.d	(4,sp),fp0
	fblt	2f
	move.l	#0x3fe00000,(4,a1)
	clr.l	(8,a1)
	jmp	(a0)
2:
	move.l	#0xbfe00000,(4,a1)
	clr.l	(8,a1)
	jmp	(a0)
1:
	fmove.l	fp1,d0
	add.l	#1,d0
	fgetman	fp0
	fbne	1f
	clr.l	d0
	bra	2f
1:
	fmove.l	#2,fp1
	fdiv	fp1,fp0
2:
	fmove.d	fp0,(4,a1)
	move.l	d0,(a1)
	jmp	(a0)

.cif4:
	move.l	(sp)+,a0
	fmove.l	(4,sp),fp0
	fmove.s	fp0,(4,sp)
	jmp	(a0)

.cif8:
	move.l	(sp)+,a0
	fmove.l	(4,sp),fp0
	fmove.d	fp0,(sp)
	jmp	(a0)


! Convert a signed 64-bit integer to a double or a single: like an unsigned
! one, but the high word has a sign.
.cif64:
	move.l	(sp)+,a0
	fmove.l	(4,sp),fp0
	bra	.Lhigh8

.cif64f:
	move.l	(sp)+,a0
	fmove.l	(4,sp),fp0
	bra	.Lhigh4

! Convert an unsigned 64-bit integer (big-endian: high at 4(sp),
! low at 8(sp)) to a double. The result overwrites the source.
.cuf64:
	move.l	(sp)+,a0
	fmove.l	(4,sp),fp0
	tst.l	(4,sp)
	bge	1f
	fsub.l	#-2147483648,fp0
	fsub.l	#-2147483648,fp0
1:
.Lhigh8:
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fmove.l	(8,sp),fp1
	tst.l	(8,sp)
	bge	2f
	fsub.l	#-2147483648,fp1
	fsub.l	#-2147483648,fp1
2:
	fadd	fp1,fp0
	fmove.d	fp0,(4,sp)
	jmp	(a0)

! Same, but produce a single at 8(sp); the caller drops the high word.
.cuf64f:
	move.l	(sp)+,a0
	fmove.l	(4,sp),fp0
	tst.l	(4,sp)
	bge	1f
	fsub.l	#-2147483648,fp0
	fsub.l	#-2147483648,fp0
1:
.Lhigh4:
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fadd	fp0,fp0
	fmove.l	(8,sp),fp1
	tst.l	(8,sp)
	bge	2f
	fsub.l	#-2147483648,fp1
	fsub.l	#-2147483648,fp1
2:
	fadd	fp1,fp0
	fmove.s	fp0,(8,sp)
	jmp	(a0)

.cuf4:
	move.l	(sp)+,a0
	fmove.l	(4,sp),fp0
	tst.l	(4,sp)
	bge	1f
	fsub.l	#-2147483648,fp0
	fsub.l	#-2147483648,fp0
1:
	fmove.s	fp0,(4,sp)
	jmp	(a0)

.cuf8:
	move.l	(sp)+,a0
	fmove.l	(4,sp),fp0
	tst.l	(4,sp)
	bge	1f
	fsub.l	#-2147483648,fp0
	fsub.l	#-2147483648,fp0
1:
	fmove.d	fp0,(sp)
	jmp	(a0)


! Convert a double to a signed 64-bit integer: its absolute value, and then
! the sign.
.cfi64:
	tst.l	(8,sp)
	bge	.cfu64
	and.l	#0x7fffffff,(8,sp)
	move.l	(sp)+,a1
	jsr	(.cfu64)
	neg.l	(8,sp)
	negx.l	(4,sp)
	jmp	(a1)

! Convert a non-negative finite double at 4(sp) to an unsigned 64-bit
! integer at 4(sp). Uses integer extraction from the IEEE-754 bits, so it
! does not depend on FPU scaling behaviour. Negative values are undefined
! by C; overflow saturates to all ones.
.cfu64:
	move.l	(sp)+,a0
	move.l	(4,sp),d0
	move.l	(8,sp),d1
	tst.l	d0
	blt	.Lcfu_zero
	move.l	d0,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	lsr.l	#1,d2
	and.l	#0x7ff,d2
	cmp.l	#1023,d2
	blt	.Lcfu_zero
	cmp.l	#1087,d2
	bge	.Lcfu_sat
	and.l	#0xfffff,d0
	or.l	#0x100000,d0
	sub.l	#1075,d2
	bge	.Lcfu_left
	neg.l	d2
.Lcfu_rloop:
	tst.l	d2
	beq	.Lcfu_store
	lsr.l	#1,d0
	roxr.l	#1,d1
	sub.l	#1,d2
	bra	.Lcfu_rloop
.Lcfu_left:
	tst.l	d2
	beq	.Lcfu_store
	lsl.l	#1,d1
	roxl.l	#1,d0
	sub.l	#1,d2
	bra	.Lcfu_left
.Lcfu_zero:
	clr.l	d0
	clr.l	d1
	bra	.Lcfu_store
.Lcfu_sat:
	move.l	#-1,d0
	move.l	#-1,d1
.Lcfu_store:
	move.l	d0,(4,sp)
	move.l	d1,(8,sp)
	jmp	(a0)

.cfi:
	move.l	(sp)+,a0
	move.l	(4,sp),d0
	cmp.l	#4,d0
	bne	1f
	fmove.s	(8,sp),fp0
	fintrz	fp0,fp0
	fmove.l	fp0,(8,sp)
	jmp	(a0)
1:
	fmove.d	(8,sp),fp0
	fintrz	fp0,fp0
	fmove.l	fp0,(12,sp)
	jmp	(a0)

.cfu:
	move.l	(sp)+,a0
	move.l	(4,sp),d0
	cmp.l	#4,d0
	bne	1f
	fmove.s	(8,sp),fp0
	fabs	fp0
	cmp.l	#0x4f000000,(8,sp)
	bge	2f
	fintrz	fp0,fp0
	fmove.l	fp0,(8,sp)
	jmp	(a0)
2:
	fadd.l	#-2147483648,fp0
	fintrz	fp0,fp0
	fmove.l	fp0,d0
	bchg	#31,d0
	move.l	d0,(8,sp)
	jmp	(a0)
1:
	fmove.d	(8,sp),fp0
	fabs	fp0
	cmp.l	#0x41e00000,(8,sp)
	bge	1f
	fintrz	fp0,fp0
	fmove.l	fp0,(12,sp)
	jmp	(a0)
1:
	fadd.l	#-2147483648,fp0
	fintrz	fp0,fp0
	fmove.l	fp0,d0
	bchg	#31,d0
	move.l	d0,(12,sp)
	jmp	(a0)

.cff4:
	move.l	(sp)+,a0
	fmove.d	(sp),fp0
	fmove.s	fp0,(4,sp)
	jmp	(a0)

.cff8:
	move.l	(sp)+,a0
	fmove.s	(sp),fp0
	fmove.d	fp0,(sp)
	jmp	(a0)

.cmf4:
	move.l	(sp)+,a0
	clr.l	d0
	fmove.s	(sp),fp0
	fmove.s	(4,sp),fp1
	fcmp	fp0,fp1
	fbeq	2f
	fblt	1f
	add.l	#1,d0
	jmp	(a0)
1:
	sub.l	#1,d0
2:
	jmp	(a0)

.cmf8:
	move.l	(sp)+,a0
	clr.l	d0
	fmove.d	(sp),fp0
	fmove.d	(8,sp),fp1
	fcmp	fp0,fp1
	fbeq	2f
	fblt	1f
	add.l	#1,d0
	jmp	(a0)
1:
	sub.l	#1,d0
2:
	jmp	(a0)

! Separate C IEEE helpers preserve the historic EM cmf entry points.
! Return exactly -1, 0, 1, or 2 (unordered); the caller removes the operands.
.cmf4u:
___ack_cmf4u:
	move.l	(sp)+,a0
	clr.l	d0
	fmove.s	(sp),fp0
	fmove.s	(4,sp),fp1
	fcmp	fp0,fp1
	fbun	3f
	fbeq	2f
	fblt	1f
	add.l	#1,d0
	jmp	(a0)
1:
	sub.l	#1,d0
2:
	jmp	(a0)
3:
	move.l	#2,d0
	jmp	(a0)

.cmf8u:
___ack_cmf8u:
	move.l	(sp)+,a0
	clr.l	d0
	fmove.d	(sp),fp0
	fmove.d	(8,sp),fp1
	fcmp	fp0,fp1
	fbun	3f
	fbeq	2f
	fblt	1f
	add.l	#1,d0
	jmp	(a0)
1:
	sub.l	#1,d0
2:
	jmp	(a0)
3:
	move.l	#2,d0
	jmp	(a0)
