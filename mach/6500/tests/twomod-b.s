.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
.sect .zero
.sect .vectors
.sect .datacopy
.extern start
.define target
.sect .text
! The other direction: this module starts at 0x8007, so the low byte of
! start is 0 and its high byte is 0x80.
target:
	nop
	lda #[start].h
	ldx #[start].l
	rts
