!
! The EM set and block operations that mach/proto/mcg/treebuilder.c hands to
! the arch as helper calls (helper_function(".and") and friends), written in
! Thumb assembly for the ACK assembler.
!
! They follow the EM stack convention: the caller pushes the arguments (the
! last one on top), the routine pops them itself and leaves its result where
! the first argument was.  Sizes are in bytes and multiples of four (EM44
! words).  r4 and r5 are preserved: they are pushed and popped around the
! work.
!

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

! ( a b size -- a op b ) word-wise
.define .and
.and:
	push	{r4, r5}
	ldr	r4, [sp, #8]		! size
	lsrs	r4, r4, #2		! words
	ldr	r5, [sp, #16]		! a0
	ldr	r0, [sp, #12]		! b0
1:
	beq	2f
	ldr	r1, [r5]
	ldr	r2, [r0]
	ands	r1, r2
	str	r1, [r5]
	adds	r5, #4
	adds	r0, #4
	subs	r4, #1
	b	1b
2:
	pop	{r4, r5}
	add	sp, #12			! the result is where a was
	bx	lr

.define .ior
.ior:
	push	{r4, r5}
	ldr	r4, [sp, #8]
	lsrs	r4, r4, #2
	ldr	r5, [sp, #16]
	ldr	r0, [sp, #12]
1:
	beq	2f
	ldr	r1, [r5]
	ldr	r2, [r0]
	orrs	r1, r2
	str	r1, [r5]
	adds	r5, #4
	adds	r0, #4
	subs	r4, #1
	b	1b
2:
	pop	{r4, r5}
	add	sp, #12
	bx	lr

.define .xor
.xor:
	push	{r4, r5}
	ldr	r4, [sp, #8]
	lsrs	r4, r4, #2
	ldr	r5, [sp, #16]
	ldr	r0, [sp, #12]
1:
	beq	2f
	ldr	r1, [r5]
	ldr	r2, [r0]
	eors	r1, r2
	str	r1, [r5]
	adds	r5, #4
	adds	r0, #4
	subs	r4, #1
	b	1b
2:
	pop	{r4, r5}
	add	sp, #12
	bx	lr

! ( a size -- ~a ), in place
.define .com
.com:
	push	{r4}
	ldr	r4, [sp, #4]		! size
	lsrs	r4, r4, #2
	ldr	r0, [sp, #8]		! a0
1:
	beq	2f
	ldr	r1, [r0]
	mvns	r1, r1
	str	r1, [r0]
	adds	r0, #4
	subs	r4, #1
	b	1b
2:
	pop	{r4}
	add	sp, #8
	bx	lr

! ( a b size -- result ) 0 if the sets are equal, 1 if not
.define .cms
.cms:
	push	{r4, r5}
	ldr	r4, [sp, #8]		! size
	lsrs	r4, r4, #2
	ldr	r5, [sp, #16]		! a0
	ldr	r0, [sp, #12]		! b0
	movs	r3, #0			! equal so far
1:
	beq	2f
	ldr	r1, [r5]
	ldr	r2, [r0]
	cmp	r1, r2
	beq	3f
	movs	r3, #1			! different
3:
	adds	r5, #4
	adds	r0, #4
	subs	r4, #1
	b	1b
2:
	pop	{r4, r5}
	add	sp, #16			! drop a, b and size
	sub	sp, #4
	str	r3, [sp]
	bx	lr

! ( block address -- ) store a block from the stack: r0 = size on entry from
! the code generator (helper_function_with_arg passes it in the return
! register).
.define .sts4
.sts4:
	ldr	r1, [sp, #0]		! destination address
	add	sp, #4			! drop it
	cmp	r0, #2
	bls	1f
	lsrs	r2, r0, #2		! words
2:
	beq	3f
	ldr	r3, [sp]
	str	r3, [r1]
	add	sp, #4
	adds	r1, #4
	subs	r2, #1
	b	2b
3:
	bx	lr
1:
	cmp	r0, #1
	bne	4f
	ldr	r3, [sp]
	strb	r3, [r1]
	add	sp, #4
	bx	lr
4:
	ldr	r3, [sp]
	strh	r3, [r1]
	add	sp, #4
	bx	lr

! ( address -- block ) load a block onto the stack: r0 = size on entry.
.define .los4
.los4:
	ldr	r1, [sp, #0]		! source address
	add	sp, #4
	cmp	r0, #2
	bls	1f
	lsrs	r2, r0, #2
	movs	r3, r0
	rsbs	r3, r3, #0
	add	sp, sp, r3		! make room for the block
	mov	r3, sp			! the block's address
2:
	beq	3f
	ldr	r4, [r1]
	str	r4, [r3]
	adds	r1, #4
	adds	r3, #4
	subs	r2, #1
	b	2b
3:
	bx	lr
1:
	sub	sp, #4
	movs	r3, #0
	cmp	r0, #1
	bne	4f
	ldrb	r3, [r1]
	b	5f
4:
	ldrh	r3, [r1]
5:
	str	r3, [sp]
	bx	lr

! The EM `case` with no matching label and no default: trap.
.define .trap_ecase
.trap_ecase:
	bkpt	0x1e
1:
	b	1b

! ( bitnumber size -- set ) create a singleton set of `size` bytes
.define .set
.set:
	ldr	r3, [sp, #0]		! size
	ldr	r4, [sp, #4]		! bit number
	add	sp, #8
	movs	r0, r3
	lsrs	r0, r0, #2		! words
	movs	r2, r3
	rsbs	r2, r2, #0
	add	sp, sp, r2		! make room for the set
	mov	r1, sp			! the set
1:
	beq	3f
	cmp	r4, #32
	bge	2f
	movs	r2, #1
	lsls	r2, r4			! the bit is in this word
	b	4f
2:
	movs	r2, #0
4:
	str	r2, [r1]
	adds	r1, #4
	subs	r4, #32
	subs	r0, #1
	b	1b
3:
	bx	lr

! ( bitset bitnumber size -- bool ) test a bit of a set
.define .inn
.inn:
	ldr	r3, [sp, #0]		! size
	ldr	r4, [sp, #4]		! bit number
	add	sp, #8
	mov	r0, sp			! the set
	add	sp, sp, r3		! drop the set from the stack
	movs	r1, r4
	lsrs	r1, r1, #5		! word index
	lsls	r1, r1, #2
	adds	r0, r0, r1
	ldr	r0, [r0]		! the word holding the bit
	movs	r2, #31
	ands	r4, r2			! bit within the word
	movs	r2, #1
	lsls	r2, r4
	ands	r0, r2
	beq	1f
	movs	r0, #1
	b	2f
1:
	movs	r0, #0
2:
	sub	sp, #4
	str	r0, [sp]
	bx	lr
