#
! Bit test on the bits of a 16-bit set (Z80 version).
! Expects on stack:	bit number
!			set to be tested
! Yields in de:	0 if bit is reset or bit number out of range,
!		1 if bit is set

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text
.define .inn2
.inn2:	pop hl
	ld (.retadr), hl

	pop de			! bit number
	pop hl			! set to be tested
	ld a, e
	cp 16
	jp nc, 3f
	cp 8
	jp nc, 1f
	ld e, a
	ld a, l			! l-reg contains the wanted bit
	jp 2f

1:	sbc a, 8
	ld e, a
	ld a, h			! h-reg contains the wanted bit

2:	dec e
	jp m, 4f
	rra
	jp 2b

3:	xor a			! return 0 if bit number out of range
4:	and 1
	ld e, a
	ld d, 0

	ld hl, (.retadr)
	jp (hl)
