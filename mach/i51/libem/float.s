#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Floating point (I51-PLAN M3.10): IEEE-754 binary32, written from the
! standard. EM float and double are both 4 bytes on the i51 platforms.
!
! A float on the EM stack is little-endian: R4 (lowest) .. R7 after
! .pop32, sign and exponent bits 7..1 in R7, exponent bit 0 in R6 bit 7.
!
! Unpacked (.funa): significand in R4 (low), R5, R6 with the hidden bit
! set in R6 bit 7, biased exponent in R7 (0: zero, 255: inf or NaN), sign
! in SIGNA. The second operand of a binary operation is kept unpacked in
! .t4 .t5 .t6 (significand) and .t7 (exponent), its sign in SIGNB.
!
! Results are rounded to nearest, ties to even (.fpk). Denormals are not
! supported: a denormal operand counts as zero, a result below the
! smallest normal number becomes zero of the same sign. Infinities
! propagate, inf - inf, 0 * inf, 0 / 0 and inf / inf give a quiet NaN,
! x / 0 gives an infinity (no trap). No exception flags.

.define .adf4, .sbf4, .mlf4, .dvf4, .ngf4, .cmf4, .fif4, .fef4
.define .cif, .cuf, .cfi
.define .adf4r, .sbf4r, .mlf4r, .dvf4r, .cmf4r
.define .adf4s, .sbf4s, .mlf4s, .dvf4s, .cmf4s
.define .cif2r, .cuf2r, .cif4r, .cuf4r, .cfi2r, .cfi4r

ACC0 = 0xe0
T3B0 = 0x18		! .t3 bit 0 (.t3 = 0x23)

! Register forms (mach/i51/be keeps 4-byte values in registers): the
! routines ending in r take a in R4..R7 and b in R0..R3 instead of the
! EM stack, those ending in s a in R0..R3 and b in R4..R7; both leave
! the result in R4..R7 (cmf4r, cmf4s and cfi2r in R6:R7).

! Unpack R4..R7 in place (see above), the sign into SIGNA; zero and
! denormals become zero.
.funa:
	mov a,r6
	rlc a
	mov a,r7
	rlc a
	mov SIGNA,c
	mov r7,a
	jz 1f
	mov a,r6
	orl a,#0x80
	mov r6,a
	ret
1:
	mov r4,a
	mov r5,a
	mov r6,a
	ret

! Unpack R4..R7 into .t4...t7, the sign into SIGNB.
.funb:
	lcall .funa
	mov c,SIGNA
	mov SIGNB,c
	mov .t4,r4
	mov .t5,r5
	mov .t6,r6
	mov .t7,r7
	ret

! Pop b, then a; both unpacked (b in .t4...t7, a in R4..R7).
.fbin:
	lcall .pop32
	lcall .funb
	lcall .pop32
	ljmp .funa

! a in R0..R3 and b in R4..R7.
.fbins:
	lcall .funb
	lcall .fcpa
	ljmp .funa

! a in R4..R7 and b in R0..R3: b into .t4...t7, a in place.
.fbinr:
	mov a,r2
	rlc a
	mov a,r3
	rlc a
	mov SIGNB,c
	mov .t7,a
	jz 1f
	mov a,r2
	orl a,#0x80
	mov .t6,a
	mov .t5,r1
	mov .t4,r0
	ljmp .funa
1:
	mov .t6,a
	mov .t5,a
	mov .t4,a
	ljmp .funa

! Exchange R0..R3 and R4..R7.
.fxch:
	mov a,r0
	xch a,r4
	mov r0,a
	mov a,r1
	xch a,r5
	mov r1,a
	mov a,r2
	xch a,r6
	mov r2,a
	mov a,r3
	xch a,r7
	mov r3,a
	ret

! R4..R7 := R0..R3.
.fcpa:
	mov a,r0
	mov r4,a
	mov a,r1
	mov r5,a
	mov a,r2
	mov r6,a
	mov a,r3
	mov r7,a
	ret

! Pack the unpacked R4..R7 (exponent in R7, sign SIGNA) unchanged.
.frep:
	mov a,r7
	mov r2,a
	sjmp .fpk5

! Normalize, round and pack: significand R6 (high), R5, R4, round byte
! R3 (bits below the last, a sticky bit ORed into its bit 0), biased
! exponent R1:R2 (signed, R2 low) for R6 bit 7 being the hidden bit,
! sign SIGNA. Result in R4..R7.
.fpk:
	mov a,r6
	jb ACC7,3f		! normalized already
	mov r0,#0		! R0 counts the shifts
	jnz 2f
	orl a,r5
	orl a,r4
	orl a,r3
	jz .fzero
1:
	mov a,r6		! whole bytes first
	jnz 2f
	xch a,r3		! (A = 0)
	xch a,r4
	xch a,r5
	mov r6,a
	mov a,r0
	add a,#8
	mov r0,a
	sjmp 1b
2:
	jb ACC7,4f
	mov a,r3
	add a,r3
	mov r3,a
	mov a,r4
	rlc a
	mov r4,a
	mov a,r5
	rlc a
	mov r5,a
	mov a,r6
	rlc a
	mov r6,a
	inc r0
	sjmp 2b
4:
	clr c			! E -= R0
	mov a,r2
	subb a,r0
	mov r2,a
	mov a,r1
	subb a,#0
	mov r1,a
3:
	mov a,r3		! round to nearest, ties to even
	jnb ACC7,5f
	cjne a,#0x80,6f
	mov a,r4
	jnb ACC0,5f
6:
	inc r4
	cjne r4,#0,5f
	inc r5
	cjne r5,#0,5f
	inc r6
	cjne r6,#0,5f
	mov r6,#0x80		! carried out: 2.0, E += 1
	inc r2
	cjne r2,#0,5f
	inc r1
5:
	mov a,r1
	jnz 7f			! E < 0 or E > 255
	mov a,r2
	jz .fzero		! E = 0: no denormals
	cpl a
	jnz .fpk5		! E < 255
7:
	jb ACC7,.fzero		! E < 0 (E = 255: A = 0)
! Signed infinity, zero (sign SIGNA) in R4..R7.
.finf:
	mov r2,#0xff
	sjmp 1f
.fzero:
	mov r2,#0
1:
	clr a
	mov r4,a
	mov r5,a
	mov r6,a
.fpk5:
	mov a,r2		! pack exponent R2, sign SIGNA
	mov c,SIGNA
	rrc a
	mov r7,a
	mov a,r6
	mov ACC7,c
	mov r6,a
	ret

! Quiet NaN in R4..R7.
.fnan:
	clr a
	mov r4,a
	mov r5,a
	mov r6,#0xc0
	mov r7,#0x7f
	ret

! A = 0 if the unpacked a (R4..R7) is not a NaN.
.fnana:
	mov a,r6
	anl a,#0x7f
	orl a,r5
	orl a,r4
	ret

! A = 0 if the unpacked b (.t4...t7) is not a NaN.
.fnanb:
	mov a,.t6
	anl a,#0x7f
	orl a,.t5
	orl a,.t4
	ret

.sbf4:
	lcall .fbin
	cpl SIGNB
	lcall .fadd
	ljmp .push32
.adf4:
	lcall .fbin
	lcall .fadd
	ljmp .push32
.sbf4r:
	lcall .fbinr
	cpl SIGNB
	ljmp .fadd
.sbf4s:
	lcall .fbins
	cpl SIGNB
	ljmp .fadd
.adf4r:
	lcall .fbinr
	ljmp .fadd
.adf4s:
	lcall .fbins
	ljmp .fadd

! a + b, unpacked operands, packed result in R4..R7.
.fadd:
	jnb SIGNA,1f		! SIGNB := the signs differ (subtract)
	cpl SIGNB
1:
	mov a,r7
	cjne a,#0xff,1f
	mov a,.t7		! a is inf or NaN
	cjne a,#0xff,9f		! b finite: a
	lcall .fnana		! both: a NaN, b NaN, or two infinities
	jnz 9f
	lcall .fnanb
	jnz 8f
	jnb SIGNB,9f
	ljmp .fnan		! inf - inf
1:
	mov a,.t7
	cjne a,#0xff,2f
	sjmp 8f			! b is inf or NaN, a finite: b
2:
	jnz 3f
	mov a,r7		! b = 0: a; -0 only for -0 + -0
	jnz 9f
	mov c,SIGNA
	anl c,/SIGNB
	mov SIGNA,c
	sjmp 9f
3:
	mov a,r7
	jnz 4f
8:
	mov r4,.t4		! a = 0: b
	mov r5,.t5
	mov r6,.t6
	mov r7,.t7
	jnb SIGNB,9f
	cpl SIGNA
9:
	ljmp .frep
4:
	clr c			! the larger exponent in a
	subb a,.t7
	jnc 5f
	mov r0,a
	mov a,r4
	xch a,.t4
	mov r4,a
	mov a,r5
	xch a,.t5
	mov r5,a
	mov a,r6
	xch a,.t6
	mov r6,a
	mov a,r7
	xch a,.t7
	mov r7,a
	jnb SIGNB,1f		! the sign of b
	cpl SIGNA
1:
	mov a,r0
	cpl a
	inc a
5:
	mov r0,a		! align b: shift right by the difference
	add a,#224
	jnc 6f
	mov r0,#32
6:
	clr a			! .t3: b's round byte; a bit shifted out
	mov .t3,a		! of it is ORed into its bit 0 (sticky)
7:
	mov a,r0
	add a,#0xf8
	jnc .fadd10
	mov r0,a
	mov a,.t3
	add a,#0xff		! C: a bit is lost
	clr a
	xch a,.t6
	xch a,.t5
	xch a,.t4
	mov .t3,a
	jnc 7b
	setb T3B0
	sjmp 7b
.fadd10:
	mov a,r0
	jz .fadd12
.fadd11:
	clr c
	mov a,.t6
	rrc a
	mov .t6,a
	mov a,.t5
	rrc a
	mov .t5,a
	mov a,.t4
	rrc a
	mov .t4,a
	mov a,.t3
	rrc a
	mov .t3,a
	jnc .fadd13
	setb T3B0
.fadd13:
	djnz r0,.fadd11
.fadd12:
	mov a,r7
	mov r2,a
	mov r1,#0
	jb SIGNB,.fadd20
	mov r3,.t3		! same signs: add (a's round byte is 0)
	mov a,r4
	add a,.t4
	mov r4,a
	mov a,r5
	addc a,.t5
	mov r5,a
	mov a,r6
	addc a,.t6
	mov r6,a
	jnc .fadd16
	rrc a			! carry out: shift right, E += 1
	mov r6,a
	mov a,r5
	rrc a
	mov r5,a
	mov a,r4
	rrc a
	mov r4,a
	mov a,r3
	rrc a
	mov r3,a
	jnc .fadd17
	orl 0x03,#1		! R3: keep the bit shifted out as sticky
.fadd17:
	inc r2
.fadd16:
	ljmp .fpk
.fadd20:
	clr c			! signs differ: subtract
	clr a
	subb a,.t3
	mov r3,a
	mov a,r4
	subb a,.t4
	mov r4,a
	mov a,r5
	subb a,.t5
	mov r5,a
	mov a,r6
	subb a,.t6
	mov r6,a
	jnc .fadd21
	cpl SIGNA		! |b| > |a| (equal exponents, so
	clr c			! R3 = 0): negate
	clr a
	subb a,r4
	mov r4,a
	clr a
	subb a,r5
	mov r5,a
	clr a
	subb a,r6
	mov r6,a
.fadd21:
	mov a,r3
	orl a,r4
	orl a,r5
	orl a,r6
	jnz .fadd16
	clr SIGNA		! x - x = +0
	sjmp .fadd16

.mlf4:
	lcall .fbin
	lcall .fmul
	ljmp .push32
.mlf4r:
	lcall .fbinr
	ljmp .fmul
.mlf4s:
	lcall .fbins
	ljmp .fmul

! a * b, unpacked operands, packed result in R4..R7.
.fmul:
	jnb SIGNB,1f		! the sign of the result
	cpl SIGNA
1:
	mov a,r7
	cjne a,#0xff,1f
	lcall .fnana		! a inf or NaN
	jnz 8f
	mov a,.t7
	jz 8f			! inf * 0
	cjne a,#0xff,7f
	lcall .fnanb
	jnz 8f
7:
	ljmp .finf
1:
	mov a,.t7
	cjne a,#0xff,2f
	lcall .fnanb		! b inf or NaN, a finite
	jnz 8f
	mov a,r7
	jnz 7b
8:
	ljmp .fnan
2:
	jz 3f
	mov a,r7
	jnz 4f
3:
	ljmp .fzero
4:
	add a,.t7		! E = ea + eb - 126, in R1 .t0
	mov r1,#0
	jnc 5f
	inc r1
5:
	add a,#130		! -126: a carry unless it borrows
	mov .t0,a
	jc 5f
	dec r1
5:
	mov a,.t4		! b with 8 significant bits or fewer
	orl a,.t5		! (0.5, 3.0, small integers) needs one row
	jz 6f
	mov a,r4		! a has: exchange the two
	orl a,r5
	jnz 6f
	mov a,r4
	xch a,.t4
	mov r4,a
	mov a,r5
	xch a,.t5
	mov r5,a
	mov a,r6
	xch a,.t6
	mov r6,a
6:
	! The 48-bit product in .t8...td: row j, a * b_j, at .t8+j; none
	! for b_j = 0. The first row made stores its 4 bytes (.fm8s), the
	! bytes below it are 0, the later rows add (.fm8).
	mov r0,#.t8
	mov a,.t4
	jz 6f
	lcall .fm8s
	mov r0,#.t9
	mov a,.t5
	jz 4f
	lcall .fm8
	sjmp 5f
4:
	mov .tc,a		! (A = 0)
	sjmp 5f
6:
	mov .t8,a		! (A = 0)
	inc r0
	mov a,.t5
	jz 6f
	lcall .fm8s
5:
	mov r0,#.ta
	mov a,.t6
	lcall .fm8
	sjmp 5f
6:
	mov .t9,a		! (A = 0)
	inc r0
	mov a,.t6
	lcall .fm8s
5:
	mov r6,.td
	mov r5,.tc
	mov r4,.tb
	mov r3,.ta
	mov a,.t8		! the low 16 bits into the sticky bit
	orl a,.t9
	jz 7f
	orl 0x03,#1		! R3: sticky
7:
	mov r2,.t0
	ljmp .fpk

! Store a (R4 R5 R6) * A in the 4 bytes at @R0.
.fm8s:
	mov r3,a
	mov BREG,r4
	mul ab
	mov @r0,a
	inc r0
	mov r2,BREG
	mov a,r5
	mov BREG,r3
	mul ab
	add a,r2
	mov @r0,a
	inc r0
	mov a,BREG
	addc a,#0
	mov r2,a
	mov a,r6
	mov BREG,r3
	mul ab
	add a,r2
	mov @r0,a
	inc r0
	clr a
	addc a,BREG
	mov @r0,a
	ret

! Add a (R4 R5 R6) * A to the bytes at @R0 (3 of them, the 4th set).
.fm8:
	mov r3,a
	mov a,r4
	mov BREG,r3
	mul ab
	add a,@r0
	mov @r0,a
	inc r0
	mov a,BREG
	addc a,#0
	mov r2,a
	mov a,r5
	mov BREG,r3
	mul ab
	add a,r2
	xch a,BREG
	addc a,#0
	xch a,BREG
	add a,@r0
	mov @r0,a
	inc r0
	mov a,BREG
	addc a,#0
	mov r2,a
	mov a,r6
	mov BREG,r3
	mul ab
	add a,r2
	xch a,BREG
	addc a,#0
	xch a,BREG
	add a,@r0
	mov @r0,a
	inc r0
	mov a,BREG
	addc a,#0
	mov @r0,a
	ret

.dvf4:
	lcall .fbin
	lcall .fdiv
	ljmp .push32
.dvf4r:
	lcall .fbinr
	ljmp .fdiv
.dvf4s:
	lcall .fbins
	ljmp .fdiv

! a / b, unpacked operands, packed result in R4..R7.
.fdiv:
	jnb SIGNB,1f		! the sign of the result
	cpl SIGNA
1:
	mov a,.t7
	cjne a,#0xff,1f
	lcall .fnanb		! b inf or NaN
	jnz 8f
	mov a,r7
	cjne a,#0xff,3f		! finite / inf = 0
	sjmp 8f			! inf / inf, NaN / inf
1:
	mov a,r7
	cjne a,#0xff,2f
	lcall .fnana		! a inf or NaN, b finite
	jnz 8f
	sjmp 7f
2:
	mov a,.t7
	jnz 4f
	mov a,r7		! x / 0
	jz 8f
7:
	ljmp .finf
8:
	ljmp .fnan
4:
	mov a,r7
	jnz 5f
3:
	ljmp .fzero
5:
	clr c			! the remainder R1 R2 R3 := a; a < b: the
	mov a,r4		! quotient is below 1, so E - 1 and the
	mov r1,a		! first step doubles the remainder
	subb a,.t4
	mov a,r5
	mov r2,a
	subb a,.t5
	mov a,r6
	mov r3,a
	subb a,.t6
	mov SIGNB,c		! (the sign is done with)
	mov a,r7		! E = ea - eb - C + 127, in .tc .td
	subb a,.t7
	mov .tc,a
	subb a,0xe0		! A - A - borrow (0xe0: ACC): 0 or -1
	mov .td,a
	mov a,.tc
	add a,#127
	mov .tc,a
	jnc 6f
	inc .td
6:
	! Restoring division: 24 quotient bits into .t6 .t5 .t4 (R0 points
	! at the byte, R7 collects it inverted: the 1 it starts with comes
	! out after 8 bits), then the round bit. b is in R4 R5 R6 meanwhile
	! (SUBB from a register is a cycle less), the quotient moves to R4
	! R5 R6 at the end. The first bit is 1: a >= b subtracts at once,
	! 2a > b after the doubling.
	mov r4,.t4
	mov r5,.t5
	mov r6,.t6
	mov r0,#.t6
	mov r7,#1
	clr c
	jnb SIGNB,3f
1:
	mov a,r1		! remainder *= 2
	add a,r1
	mov r1,a
	mov a,r2
	rlc a
	mov r2,a
	mov a,r3
	rlc a
	mov r3,a
	jc 5f			! the remainder is above 2^24: subtract
	subb a,r6		! the high bytes decide, unless equal (C = 0)
	jc 4f			! remainder < b: bit 0
	jnz 3f
	mov a,r1
	subb a,r4
	mov a,r2
	subb a,r5
	jc 4f
3:
	mov a,r1		! remainder -= b (C = 0, no borrow: C stays 0)
	subb a,r4
	mov r1,a
	mov a,r2
	subb a,r5
	mov r2,a
	mov a,r3
	subb a,r6
	mov r3,a
4:
	mov a,r7
	rlc a
	mov r7,a
	jnc 1b
9:
	cpl a
	cjne r0,#.t3,6f
	rr a			! the round bit into R3 bit 7, and the
	anl a,#0x80		! remainder as the sticky bit
	xch a,r3
	orl a,r1
	orl a,r2
	jz 7f
	orl 0x03,#1		! R3: sticky
7:
	mov r4,.t4
	mov r5,.t5
	mov r6,.t6
	mov r2,.tc
	mov r1,.td
	ljmp .fpk
6:
	mov @r0,a		! a quotient byte
	mov r7,#1
	dec r0
	cjne r0,#.t3,1b
	mov r7,#0x80		! one bit only: the round bit
	sjmp 1b
5:
	clr c			! (above 2^24: the 24-bit difference borrows)
	mov a,r1
	subb a,r4
	mov r1,a
	mov a,r2
	subb a,r5
	mov r2,a
	mov a,r3
	subb a,r6
	mov r3,a
	mov a,r7			! bit 1 (inverted: 0)
	add a,r7
	mov r7,a
	jnc 1b
	sjmp 9b

! Negate the float on top of the stack, in place.
.ngf4:
	mov a,.spl
	add a,#3
	mov DPL,a
	clr a
	addc a,.sph
	mov DPH,a
	movx a,@dptr
	xrl a,#0x80
	movx @dptr,a
	ret

! Compare: pop b, pop a, push -1, 0 or 1 for a < b, a = b, a > b.
! +0 and -0 are equal, and a subnormal is zero (arithmetic's .funa input
! contract). With a NaN the result is 1: unequal, and neither < nor <=
! hold (> and >= do: one word cannot say "unordered").
.cmf4:
	lcall .pop32b		! b in R0..R3
	lcall .pop32		! a in R4..R7
	lcall .cmf4r
	ljmp .push16

! The same with a in R4..R7 and b in R0..R3 (.cmf4s: the other way),
! the result in R6:R7. Each operand becomes a key, a 32-bit integer in
! the same order: 0 for a zero or subnormal, the bits for a positive
! number, their magnitude negated for a negative one; the keys are then
! compared as signed integers.
.cmf4s:
	lcall .fxch
.cmf4r:
	mov a,r6		! a: the exponent in A, the sign in C
	rlc a
	mov a,r7
	rlc a
	jz 1f			! zero or subnormal: key 0
	cpl a
	jnz 2f			! not inf or NaN
	mov a,r6
	anl a,#0x7f
	orl a,r5
	orl a,r4
	jnz 9f			! NaN
2:
	jnc 3f			! positive: the bits
	clr c			! negative: 0 - magnitude
	clr a
	subb a,r4
	mov r4,a
	clr a
	subb a,r5
	mov r5,a
	clr a
	subb a,r6
	mov r6,a
	mov a,r7
	anl a,#0x7f
	mov r7,a
	clr a
	subb a,r7
	mov r7,a
	sjmp 3f
1:
	mov r4,a
	mov r5,a
	mov r6,a
	mov r7,a
3:
	mov a,r2		! b the same, in R0..R3
	rlc a
	mov a,r3
	rlc a
	jz 1f
	cpl a
	jnz 2f
	mov a,r2
	anl a,#0x7f
	orl a,r1
	orl a,r0
	jnz 9f
2:
	jnc 3f
	clr c
	clr a
	subb a,r0
	mov r0,a
	clr a
	subb a,r1
	mov r1,a
	clr a
	subb a,r2
	mov r2,a
	mov a,r3
	anl a,#0x7f
	mov r3,a
	clr a
	subb a,r3
	mov r3,a
	sjmp 3f
1:
	mov r0,a
	mov r1,a
	mov r2,a
	mov r3,a
3:
	mov a,r7		! signs of the keys differ: a < b if a < 0
	xrl a,r3
	jnb ACC7,4f
	mov a,r7
	rlc a
	sjmp 5f
4:
	clr c			! same sign: a - b, borrow when a < b
	mov a,r4
	subb a,r0
	mov r4,a
	mov a,r5
	subb a,r1
	orl a,r4
	mov r4,a
	mov a,r6
	subb a,r2
	orl a,r4
	mov r4,a
	mov a,r7
	subb a,r3
	orl a,r4
	jz 6f			! equal
5:
	jc 7f
9:
	mov r6,#1		! a > b, or a NaN
	mov r7,#0
	ret
6:
	mov r6,a
	mov r7,a
	ret
7:
	mov r6,#0xff
	mov r7,#0xff
	ret
! Integer to float: destination size on top, then source size (2 or
! 4), then the value. cif signed, cuf unsigned.
.cif:
	setb F0
	sjmp .fcvi
.cuf:
	clr F0
.fcvi:
	lcall .pop16		! destination size: 4
	lcall .pop16
	mov a,r6
	cjne a,#4,2f
	lcall .pop32
	lcall .fcv4
	ljmp .push32
2:
	lcall .pop16
	mov a,r6
	mov r4,a
	mov a,r7
	mov r5,a
	lcall .fcv2
	ljmp .push32

! The same in registers: a 2-byte source in R4:R5, a 4-byte one in
! R4..R7; the result in R4..R7.
.cif2r:
	setb F0
	sjmp .fcv2
.cuf2r:
	clr F0
.fcv2:
	clr a			! extend: 0, or for cif the sign
	jnb F0,1f
	mov a,r5
	rlc a
	subb a,0xe0		! A - A - C (0xe0: ACC): 0 or -1
1:
	mov r6,a
	mov r7,a
	sjmp .fcv4
.cif4r:
	setb F0
	sjmp .fcv4
.cuf4r:
	clr F0
.fcv4:
	clr SIGNA
	jnb F0,4f
	mov a,r7
	jnb ACC7,4f
	setb SIGNA		! negative: magnitude
	lcall .neg4567
4:
	mov a,r7		! the 32 bits as significand R6..R3
	xch a,r6
	xch a,r5
	xch a,r4
	mov r3,a
	mov r2,#158		! 127 + 31
	mov r1,#0
	ljmp .fpk

! Float to integer, truncating: destination size (2 or 4) on top, then
! source size, then the value; cfu too. Out of range (and NaN): 0x8000 or
! 0x80000000. cfu of a negative value gives its negation modulo 2^n.
.cfi:			! cfi and cfu
	lcall .pop16
	mov .t0,r6		! destination size
	lcall .pop16
	lcall .pop32
	lcall .fcfi
	mov a,.t0
	cjne a,#2,1f
	ljmp .push16
1:
	ljmp .push32

! The same in registers: the float in R4..R7, a 2-byte result in R6:R7,
! a 4-byte one in R4..R7.
.cfi2r:
	mov .t0,#2
	sjmp .fcfi
.cfi4r:
	mov .t0,#4
.fcfi:
	lcall .funa
	mov a,#158		! s = 158 - E: |x| = (M << 8) >> s,
	clr c			! M the significand R4..R6
	subb a,r7
	jc 6f			! E > 158: out of range (inf and NaN too)
	mov r0,a
	add a,#224
	jc 8f			! s >= 32: |x| < 1
	mov a,.t0
	cjne a,#2,1f
	mov a,r0		! 2 bytes: s < 16 is out of range
	cjne a,#16,1f
1:
	jc 6f
	clr a			! M << 8 in R4..R7
	xch a,r4
	xch a,r5
	xch a,r6
	mov r7,a
2:
	mov a,r0		! >> s: whole bytes first
	add a,#0xf8
	jnc 3f
	mov r0,a
	clr a
	xch a,r7
	xch a,r6
	xch a,r5
	mov r4,a
	sjmp 2b
3:
	mov a,r0
	jz 4f
5:
	clr c
	mov a,r7
	rrc a
	mov r7,a
	mov a,r6
	rrc a
	mov r6,a
	mov a,r5
	rrc a
	mov r5,a
	mov a,r4
	rrc a
	mov r4,a
	djnz r0,5b
4:
	jnb SIGNA,9f
	lcall .neg4567
	sjmp 9f
8:
	mov r7,#0		! 0
	sjmp 1f
6:
	mov r7,#0x80		! out of range: 0x80000000, 0x8000
1:
	clr a
	mov r4,a
	mov r5,a
	mov r6,a
	mov a,.t0
	cjne a,#2,9f
	mov a,r7
	mov r5,a
9:
	mov a,.t0
	cjne a,#2,.cfu10
	mov a,r4
	mov r6,a
	mov a,r5
	mov r7,a
.cfu10:
	ret

! Split: x = f * 2^e, 0.5 <= |f| < 1. Pop x, push f, then e (a word).
! 0, denormals, inf and NaN: f = x (a denormal becomes 0), e = 0.
.fef4:
	lcall .pop32
	mov r2,#0
	mov r3,#0
	mov a,r6
	rlc a
	mov a,r7
	rlc a
	jz 2f
	cpl a
	jz 1f
	cpl a
	clr c
	subb a,#126
	mov r2,a
	clr a
	subb a,#0
	mov r3,a
	mov a,r7		! exponent 126
	anl a,#0x80
	orl a,#0x3f
	mov r7,a
	mov a,r6
	anl a,#0x7f
	mov r6,a
1:
	lcall .push32
	mov a,r2
	mov r6,a
	mov a,r3
	mov r7,a
	ljmp .push16
2:
	mov r4,a		! zero or denormal: signed zero
	mov r5,a
	mov r6,a
	mov a,r7
	anl a,#0x80
	mov r7,a
	sjmp 1b

! Multiply and split: pop b, pop a; push the fraction of a * b, then its
! integer part (both with the sign of the product).
.fif4:
	lcall .fbin
	lcall .fmul
	mov a,r6
	rlc a
	mov a,r7
	rlc a
	clr c
	subb a,#127
	jc 3f			! |x| < 1: integer part 0
	mov r0,a
	clr c
	subb a,#23
	jnc 4f			! integral (or inf, NaN): fraction 0
	mov a,#23		! clear the 23 - k fraction bits
	clr c
	subb a,r0
	mov r0,a
	mov a,#0xff
	mov .t0,a
	mov .t1,a
	mov .t2,a
1:
	clr c
	mov a,.t0
	rlc a
	mov .t0,a
	mov a,.t1
	rlc a
	mov .t1,a
	mov a,.t2
	rlc a
	mov .t2,a
	djnz r0,1b
	orl .t2,#0x80
	lcall .push32		! x
	mov a,r4
	anl a,.t0
	mov r4,a
	mov a,r5
	anl a,.t1
	mov r5,a
	mov a,r6
	anl a,.t2
	mov r6,a
	push 4
	push 5
	push 6
	push 7
	lcall .push32		! integer part
	lcall .sbf4		! fraction = x - integer part
	sjmp 6f
3:
	lcall .push32		! fraction x
	sjmp 5f
4:
	push 4
	push 5
	push 6
	push 7
	lcall 5f		! fraction: signed zero
6:
	pop 7
	pop 6
	pop 5
	pop 4
	ljmp .push32
5:
	clr a
	mov r4,a
	mov r5,a
	mov r6,a
	mov a,r7
	anl a,#0x80
	mov r7,a
	ljmp .push32
