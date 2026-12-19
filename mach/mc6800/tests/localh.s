.sect .zero
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
! A label 0x104 bytes into .rom: its high byte is one more than the
! section base, so a section-relative .h relocation must carry the high
! half of the offset (the low half 4 must not disturb it when the section
! base is 256-byte aligned).
.sect .rom
.space 260
here:
.sect .text
	ldaa #[here].h
	ldab #[here].l
	rts
