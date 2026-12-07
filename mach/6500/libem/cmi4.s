.define Cmi4
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

! This subroutine compares two signed fourbyte integers.
! If T is pushed first and than S, the routine will return:
!    -1   if S < T,
!     0   if S = T,
!     1   if S > T.
!
! Sbi4 leaves the loop with "inx", so N does not describe the
! subtraction; the sign comes from the top byte (in Y) instead.  V is
! untouched by the loop and by Pop, so an overflowing difference (for
! example 2147483647 - (-1)) is still recognised and its sign inverted.

Cmi4:
	jsr Sbi4	! subtract operands
	jsr Pop		! result (lowbyte, lowbyte+1)
	stx ARTH
	sta ARTH+1
	jsr Pop		! result (lowbyte+2, lowbyte+3)
	stx EXG		! lowbyte+2
	tay		! Y = lowbyte+3; N is its sign bit
	bvs 5f		! overflow: the sign is inverted
	bmi 3f		! no overflow, negative: S < T
	jmp 1f
    5:	bpl 3f		! overflow, positive sign bit: S < T
	jmp 1f
    3:	lda #0x0FF	! S < T
	tax		! AX becomes -1
	rts
    1:	cpy #0		! the four bytes are zero?
	bne 2f
	lda EXG
	bne 2f
	lda ARTH+1
	bne 2f
	lda ARTH
	bne 2f
	lda #0		! S = T
	tax		! AX becomes 0
	rts
    2:	lda #0		! S > T
	ldx #1		! AX becomes 1
	rts
