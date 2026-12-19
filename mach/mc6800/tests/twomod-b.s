.sect .zero
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
.extern start
.define target
.sect .text
! The other direction: this module starts at 0x8100, so the low byte of
! start is 0 and its high byte is 0x80.
target:
	nop
	ldaa #[start].h
	ldab #[start].l
	rts
