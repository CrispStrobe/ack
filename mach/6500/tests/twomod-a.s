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
! Low and high byte of an external symbol, and a 16-bit absolute jump:
! all three have to be relocated by led.
start:
	lda #[target].h
	ldx #[target].l
	jmp target
