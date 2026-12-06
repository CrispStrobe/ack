.define	.trp
.sect .text
.sect .rom
.sect .data
.sect .bss

	.sect .text
.trp:
! On entry the stack holds the return address and a long error number.
! Save the registers the EM trap contract promises to preserve, then either
! ignore the trap (bit <error> in .ignmask), call the installed EM trap
! handler (.trppc), or print a diagnostic and exit.

	movem.l	d0/d1/a0,-(sp)
	move.l	12(sp),a0		! return address
	move.l	16(sp),d0		! error number
	move.l	a0,16(sp)
	move.l	d0,12(sp)
	cmp.l	#16,d0
	bcc	1f
	move.l	.ignmask,d1
	btst	d0,d1
	bne	3f
1:
	move.l	.trppc,a0
	move.l	a0,d1
	beq	9f
	clr.l	.trppc
	move.l	d0,-(sp)
	jsr	(a0)
	add.l	#4,sp
3:
	movem.l	(sp)+,d0/d1/a0
	add.l	#4,sp
	rts
9:
	move.l	d0,-(sp)
	pea	fmt
	jsr	.diagnos
	jmp	EXIT

	.sect .data
fmt:	.asciz	"EM trap %d called\n"
.align 2
