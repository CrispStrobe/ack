! Thumb (ARMv6-M) assembler test corpus: every instruction form the
! assembler encodes, assembled byte for byte against
! `arm-none-eabi-as -mcpu=cortex-m0`.
!
! Keep this file free of directives other than the four section names, so
! that the ACK assembler and GNU as produce the same byte stream.
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

! pc-relative literal load and adr (at offset 0, where the word alignment
! of the pc-relative base is free)
	ldr	r0, [pc, #1020]
	ldr	r7, [pc, #4]
	adr	r1, adr_target
	adr	r2, adr_target
	ldr	r3, adr_target
	ldr	r4, adr_target

! shifts, immediate and register forms
	lsls	r0, r1, #3
	lsrs	r2, r3, #1
	asrs	r4, r5, #32
	lsls	r0, r1, #31
	lsls	r6, r7
	lsrs	r0, r1
	asrs	r2, r3

! add/subtract in all five shapes
	adds	r0, #255
	subs	r1, #1
	adds	r2, r3, #7
	subs	r4, r5, #0
	adds	r6, r7, r0
	subs	r1, r2, r3
	add	r0, r1
	add	r7, sp, #0
	add	r0, sp, #1020
	add	sp, #508
	sub	sp, #4
	add	sp, sp, r0
	add	sp, r3

! move and compare
	movs	r0, #42
	movs	r1, r2
	mov	sp, r7
	mov	r0, pc
	mov	r1, r2
	mov	r8, r1
	cmp	r0, #5
	cmp	r1, r2
	cmp	r9, r0

! data processing, register form
	ands	r0, r1
	eors	r2, r3
	adcs	r4, r5
	sbcs	r6, r7
	rors	r0, r1
	tst	r2, r3
	rsbs	r4, r5, #0
	cmn	r6, r7
	orrs	r0, r1
	muls	r2, r3
	bics	r4, r5
	mvns	r6, r7
	negs	r0, r1
	rsbs	r2, r3, #0

! extension and byte reversal
	sxth	r0, r1
	sxtb	r2, r3
	uxth	r4, r5
	uxtb	r6, r7
	rev	r0, r1
	rev16	r2, r3
	revsh	r4, r5

! loads and stores: immediate, register offset, sp relative
	ldr	r0, [r1, #124]
	str	r2, [r3, #4]
	ldrb	r4, [r5, #31]
	strb	r6, [r7, #0]
	ldrh	r0, [r1, #62]
	strh	r2, [r3, #2]
	ldr	r0, [r1, r2]
	str	r3, [r4, r5]
	ldrb	r6, [r7, r0]
	strb	r1, [r2, r3]
	ldrh	r4, [r5, r6]
	strh	r7, [r0, r1]
	ldrsb	r2, [r3, r4]
	ldrsh	r5, [r6, r7]
	ldr	r0, [sp, #1020]
	str	r1, [sp, #0]
	ldr	r2, [r3]
	str	r4, [r5]

! stack
	push	{r7, lr}
	push	{r0, r1, r2, r3, r4, r5, r6, r7}
	push	{r0-r3}
	pop	{r7, pc}
	pop	{r0-r7}
	pop	{r4-r7, pc}
	ldmia	r6, {r2, r3}
	ldmia	r1, {r0, r1, r7}
	ldm	r7, {r0-r6}
	stmia	r0, {r1}
	stmia	r2, {r2, r5-r7}
	stm	r7, {r0-r3}

! branches: forward, backward, conditional, long
	b	b_forward
	beq	adr_target
	bne	b_forward
	b	1f
1:	b	1b
	bl	b_forward
	bl	1b
1:	bx	lr
	bx	r3
	blx	r4

! exception, hint and barrier instructions
	svc	#5
	svc	1
	bkpt	0xab
	bkpt	0
	nop
	yield
	wfe
	wfi
	sev
	dmb	sy
	dsb	sy
	isb	sy

! system registers
	mrs	r0, primask
	mrs	r3, apsr
	msr	primask, r0
	msr	control, r1
	cpsid	i
	cpsie	i
	cpsid	f
	cpsie	f

b_forward:
	movs	r0, #0

adr_target:
	movs	r0, #1
