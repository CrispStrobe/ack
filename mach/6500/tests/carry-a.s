.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
.sect .zero
.sect .vectors
.sect .datacopy
.extern target
.define start
.sect .text
! The other module's target is placed at 0x81FF, so target+1 is 0x8200:
! the high byte must come out as 0x82, which only works if the low-byte
! carry is applied to the symbol address (RELO1HC), not lost with the
! addend.
start:
	lda #[target+1].h
	ldx #[target+1].l
	rts
