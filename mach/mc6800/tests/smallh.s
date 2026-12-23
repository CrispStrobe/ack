.sect .zero
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
! A label less than 256 bytes into .rom: its high byte is right at any
! address, also where adding the low byte carries.
.sect .rom
.space 8
here:
.sect .text
	ldaa #[here].h
	ldab #[here].l
	rts
