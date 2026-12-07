.define Cmi
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

! This subroutine compares two signed twobyte integers.
! If T is pushed first and than S, the routine will return:
!   -1  if S < T,
!    0  if S = T,
!    1  if S > T.
!
! The sign of the difference is N xor V: 32767 - (-1) is 0x8000 with
! N=1 and V=1, and it is positive, while a plain "bpl" reads N and calls
! it negative.  That made "big > -1" false.


Cmi:
	jsr Sbi2	! subtract operands; N and V describe the result
	bvc 1f		! no overflow: N is the sign
	bmi 3f		! overflow, N=1: the difference is positive
	jmp 2f		! overflow, N=0: negative
    1:	bmi 2f		! no overflow, N=1: S < T
	jmp 3f		! no overflow, N=0: S >= T
    2:	lda #0x0FF	! S < T
	tax		! AX becomes -1
	rts
    3:	beq 4f		! equal high bytes?
	lda #0		! S > T
	ldx #1		! AX becomes 1
	rts
    4:	txa
	bne 3b		! low bytes differ: S > T
	lda #0		! S = T
	tax		! AX becomes 0
	rts


