.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
.sect .zero
.sect .vectors
.sect .datacopy
.extern ext
.sect .text
! The high byte of an undefined external plus an unaligned offset above
! 255 cannot be expressed in one byte (RELO1HC only carries 0..255,
! RELO1HI only whole pages), so the assembler must refuse it instead of
! emitting a wrong byte.
	lda #[ext+260].h
