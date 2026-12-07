!
! Block move of words between buffers -- the EM `bls` operation that a
! structure assignment compiles to.
!
! EM stack on entry: ( src dst len -- ) with len on top; the routine pops all
! three words, like the other backends' .bls4.
!

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

.define .bls4
.bls4:
	ldr	r0, [sp, #0]		! len in bytes
	ldr	r1, [sp, #4]		! destination
	ldr	r2, [sp, #8]		! source
	add	sp, #12
	lsrs	r0, r0, #2		! words
	beq	2f
1:
	ldr	r3, [r2]
	str	r3, [r1]
	adds	r2, #4
	adds	r1, #4
	subs	r0, #1
	bne	1b
2:
	bx	lr
