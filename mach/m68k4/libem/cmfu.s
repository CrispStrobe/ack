.define ___ack_cmf4u, ___ack_cmf8u
.sect .text
.sect .rom
.sect .data
.sect .bss

! IEEE unordered-comparison helpers used by the C front end.  A plain
! MC68000 has no floating point unit and this port does not yet link the
! prototype soft-float library (mach/proto/fp), so a call here reports an
! undefined real through the standard EM trap mechanism.

	.sect .text
EFUND = 9

___ack_cmf4u:
___ack_cmf8u:
	move.l	#EFUND,-(sp)
	jmp	.trp

.align 2
