.sect .zero
.sect .text
.sect .rom
.sect .data
.sect .bss
.extern ext
.sect .text
! The high byte of an undefined external plus a non-page-aligned offset
! cannot be relocated (the low byte of the sum would be lost), so the
! assembler must refuse this instead of emitting a wrong byte.
	lda #[ext+4].h
