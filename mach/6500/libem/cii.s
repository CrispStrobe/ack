.define Cii, Cuu
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

! Convert an integer on the EM stack: Cii sign-extends, Cuu zero-extends.
!
!   in:  X = destination size, stack: source size (word), value
!   out: the converted value on the stack
!
! The code generator pushes the source size and leaves the destination
! size in X (see the cii/cuu rows in cg/table).  A 4-byte value is two
! words with the low word on top; narrower values are the low byte(s) of
! their word.  Narrowing drops the high bytes.

Cii:
	lda #0xFF		! fill for a negative source
	sta CFILL
	jmp 1f
Cuu:
	lda #0			! unsigned: always zero fill
	sta CFILL
1:
	stx CVDST		! destination size
	jsr Pop			! source size
	stx CVSRC

	jsr Pop			! low word of the value
	sta CVAL+1
	stx CVAL
	lda #0
	sta CVAL+2
	sta CVAL+3
	lda CVSRC
	cmp #4
	bne 2f
	jsr Pop			! high word of the value
	sta CVAL+3
	stx CVAL+2
2:
! Sign extension: only when the source is narrower than the destination
! and its top bit is set.
	lda CFILL
	beq 9f
	lda CVSRC
	cmp #1
	beq 3f
	cmp #2
	bne 9f
	lda CVAL+1
	bpl 9f
	lda #0xFF
	sta CVAL+2
	sta CVAL+3
	jmp 9f
3:	lda CVAL
	bpl 9f
	lda #0xFF
	sta CVAL+1
	sta CVAL+2
	sta CVAL+3
9:
! Push the destination width; the low word must end up on top.
	lda CVDST
	cmp #4
	bne 8f
	ldx CVAL+2
	lda CVAL+3
	jsr Push
8:	ldx CVAL
	lda CVAL+1
	jsr Push
	rts
