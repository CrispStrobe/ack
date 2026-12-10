#
! %e %f %g %E %F %G of the i51 formatter (i51/doprnt.c), in libfp.a
! (I51-PLAN M3.27, M3.30). It replaces a C version (core/printf/
! fltfmt.c, removed) with the same output from about a third of the
! code, and no xdata of its own.
!
! void _doprnt_flt(void): the item in _doprnt_fa (core/printf/doprnt.h,
! at _doprnt_buf+20: v +20..23, width +24, precision +26, c +28, flags
! +29), put out through _doprnt_out() (its register entry: the character
! in R6:R7). A double is an IEEE single, least significant byte first.
!
! The method: |v| = m * 2^e exactly, as a fixed-point number of 20
! bytes (NB, least significant first, the binary point after BPA - NB
! bytes); the digits are made from it exactly, and rounding is to
! nearest, ties to even. q = 200 + the digit's decimal position (0 is
! units) names a digit.
!
! Once (SETUP), into _doprnt_buf[0..19], whose integer digits the item
! does not use: the integer part's digits, divided off by 10, two to a
! byte (0..99), digit i in byte i / 2, the units for an even i (39
! digits at most); and the fraction's KB bytes at [20 - KB..19]. They
! do not meet: with a fraction there are at most 8 integer digits, with
! more than 4 bytes of fraction none. An integer digit is read from
! there. The fraction's digits come in order from multiplying it by 10
! in place (GQ: the q of the next; by 100 for two digits passed over),
! and from v again (RESET) when a pass goes back up. A digit below
! position -149 is 0 (2^-149 has 149 decimals), which DIGIT returns for
! any q below 51.
!
! A first pass (SCAN) rounds the digits to be shown and finds the last
! that the rounding leaves nonzero (for %g's trimming); the digits are
! made again as they are put out.
!
! Internal RAM: NB at 0x30..0x43 (the leaf block and the start of the
! pool), only while it is in use; the state that lives across
! _doprnt_out() in the pool, which _doprnt_out() preserves, and GQ KB FT
! in .t, which OUT saves around it; the rest in .t (not .tf, whose bits
! are the runtime's). The pool is saved on entry and restored on return.

DPL = 0x82
DPH = 0x83
ACC = 0xe0
BREG = 0xf0

BPA = 0x20		! .t: NB + the bytes below the binary point
L9 = 0x22		! SCAN: q of the last digit that is not 9 (255: none)
NZ = 0x23		! SCAN: q of the last nonzero digit (255: none)
LD = 0x24		! SCAN: the last digit
QF = 0x25		! q of the first nonzero digit (200 for 0)
PL = 0x26		! the precision
PH = 0x27
TRIM = 0x28		! %g without #: trailing zeroes removed
CY = 0x29		! rounding carries out, to a leading 1
TOP = 0x2a		! SETUP: the top byte of the integer part
GQ = 0x2b		! the q of the fraction's next digit
KB = 0x2c		! the fraction's bytes
FT = 0x2d		! of them, those up to the top nonzero one
LDIG = 0x2e		! the digit at GQ + 1 (not across OUT)

NB = 0x30		! the number, 20 bytes

Q = 0x44		! pool: the q of the next digit
QTOP = 0x45		! the q of the first digit shown (0: inf or nan)
QKEY = 0x46		! SCAN's result: the last digit that rounding changes
UP = 0x47		! nonzero if the digits round up
POINT = 0x48		! nonzero if a point is put out
PTC = 0x49		! digits before the point
CNL = 0x4a		! a count
CNH = 0x4b
PADL = 0x4c		! the fill
PADH = 0x4d
SIGN = 0x4e		! the sign character, 0 if none
CHR = 0x4f		! the fill character

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define __doprnt_flt

__doprnt_flt:
	mov r0,#0x40		! save the pool
1:
	mov a,@r0
	push ACC
	inc r0
	cjne r0,#0x50,1b

	mov dptr,#__doprnt_buf+23	! the sign; |v| in place
	movx a,@dptr
	mov r7,a
	anl a,#0x7f
	movx @dptr,a
	lcall .Fgetfl
	mov r6,a
	mov SIGN,#0x2d		! '-'
	mov a,r7
	jb ACC+7,2f
	mov SIGN,#0x2b		! '+' for FL_SIGN
	mov a,r6
	jb ACC+1,2f
	mov SIGN,#0x20		! ' ' for FL_SPACE
	jb ACC+2,2f
	mov SIGN,#0
2:
	mov dptr,#__doprnt_buf+26	! the precision, 6 if none
	movx a,@dptr
	mov PL,a
	inc dptr
	movx a,@dptr
	mov PH,a
	jnb ACC+7,3f
	mov PL,#6
	mov PH,#0
3:
	lcall .Funpack
	mov r3,a		! the exponent
	mov a,r4
	orl a,r5
	orl a,r6		! the mantissa, nonzero
	cjne r3,#255,.Ffin

	jz 4f			! inf or nan: "inf" "INF" "nan" "NAN"
	mov a,#6
4:
	mov r2,a
	lcall .Fgetc
	cjne a,#0x61,5f		! C: upper case
5:
	mov a,r2
	jnc 6f
	add a,#3
6:
	mov Q,a			! the index of the string
	lcall .Fgetfl		! no zero fill
	anl a,#0xef
	movx @dptr,a
	mov CNL,#3
	clr a
	mov QTOP,a
	mov CNH,a
	mov POINT,a
	mov r3,a
	sjmp .Flen

.Ffin:
	orl a,r3
	mov TRIM,a
	lcall .Fsetup		! Q: the top integer digit
	mov a,TRIM
	jz 7f			! 0
8:
	lcall .Fdigit		! then the first nonzero digit from there
	jnz 7f
9:
	dec Q
	mov a,FT		! two 0 digits at a time while the
	clr c			! fraction's top byte is 0 (below 1/256)
	subb a,KB
	jnc 8b
	mov a,#100
	lcall .Fmul
	dec GQ
	dec GQ
	dec Q
	sjmp 9b
7:
	mov QF,Q

	mov TRIM,#0
	lcall .Fgetc
	orl a,#0x20
	cjne a,#0x67,.Fef	! 'g'
	! %g: precision significant digits (at least 1); %e's form for an
	! exponent X (after rounding) below -4 or not below the precision,
	! else %f's with precision - 1 - X; trailing zeroes removed without #
	mov a,PL
	orl a,PH
	jnz 1f
	inc PL
1:
	mov QTOP,QF
	mov CNL,PL
	mov CNH,PH
	lcall .Fscan
	mov a,QF
	add a,CY
	mov r2,a		! 200 + X
	clr c
	subb a,#196
	jc .Fge			! X < -4
	subb a,#4
	jc .Fgf			! X < 0
	mov r3,a
	mov a,PH
	jnz .Fgf
	mov a,r3
	clr c
	subb a,PL
	jc .Fgf			! X < precision
.Fge:
	lcall .Fgetc		! %e: c - 2, precision - 1
	dec a
	dec a
	movx @dptr,a
	mov a,#1
	sjmp 2f
.Fgf:
	mov a,r2		! %f: precision - (1 + X)
	add a,#57
2:
	lcall .Fsubp
	lcall .Fgetfl
	anl a,#8
	jnz .Fef
	inc TRIM

.Fef:
	! %e: from the first nonzero digit, precision + 1 digits;
	! %f: from the units or the first integer digit, through precision
	! decimals
	lcall .Fise
	jnz 1f
	mov a,QF
	mov QTOP,a
	mov a,#1
	sjmp 3f
1:
	mov a,QF
	cjne a,#200,2f
2:
	jnc 4f
	mov a,#200
4:
	mov QTOP,a
	add a,#57		! - 199
3:
	add a,PL
	mov CNL,a
	clr a
	addc a,PH
	mov CNH,a
	lcall .Fscan

	! r2: the digits before the point; r3: 4 for an exponent; r4: the q
	! of the last digit before the point
	lcall .Fise
	jnz 1f
	mov r2,#1
	mov r3,#4
	mov r4,QTOP
	sjmp 2f
1:
	mov a,QTOP
	add a,#57
	add a,CY
	mov r2,a
	mov r3,#0
	mov r4,#200
2:
	mov PTC,r2
	mov CNL,PL		! the decimals: the precision, or with
	mov CNH,PH		! TRIM up to the last nonzero digit
	mov a,TRIM
	jz 3f
	mov CNH,#0
	mov a,r4
	clr c
	subb a,QKEY
	jnc 4f
	clr a
4:
	mov CNL,a
3:
	mov a,CNL		! a point if there are decimals, or with #
	orl a,CNH
	jnz 5f
	lcall .Fgetfl
	anl a,#8
	jz 6f
5:
	mov a,#1
6:
	mov POINT,a
	mov a,r2		! the digits shown
	add a,CNL
	mov CNL,a
	clr a
	addc a,CNH
	mov CNH,a
	mov Q,QTOP		! QTOP from here: 200 + the exponent
	mov a,QTOP
	add a,CY
	mov QTOP,a

.Flen:
	! the fill: width - (digits + point + exponent + sign), if positive
	mov a,SIGN
	jz 7f
	inc r3
7:
	mov a,POINT
	add a,r3
	add a,CNL
	mov r6,a
	clr a
	addc a,CNH
	mov r7,a
	mov dptr,#__doprnt_buf+24
	movx a,@dptr
	clr c
	subb a,r6
	mov PADL,a
	inc dptr
	movx a,@dptr
	subb a,r7
	mov PADH,a
	jnb ACC+7,8f
	mov PADL,#0
	mov PADH,#0
8:
	lcall .Fgetfl		! spaces, sign, zeroes, the item, spaces
	anl a,#0x11
	jnz 1f
	mov a,#0x20
	lcall .Fpad
1:
	mov a,SIGN
	jz 2f
	lcall .Fout
2:
	lcall .Fgetfl
	jnb ACC+4,3f
	mov a,#0x30
	lcall .Fpad
3:
	mov a,QTOP
	jnz 5f
4:
	mov a,Q			! inf or nan
	mov dptr,#.Fstr
	movc a,@a+dptr
	lcall .Fout
	inc Q
	djnz CNL,4b
	sjmp .Ftail
5:
	xrl a,Q			! a carry out: the leading 1
	jz .Floop
	mov a,#0x31
	lcall .Fout
	dec PTC
	lcall .Fdeccn
.Floop:
	mov a,PTC
	jnz 6f
	mov a,POINT
	jz 6f
	mov POINT,#0
	mov a,#0x2e
	lcall .Fout
6:
	dec PTC
	lcall .Ftstcn
	jz .Fexp
	lcall .Fdigit		! the digit, rounded
	mov r2,a
	mov a,UP
	jz 7f
	mov a,Q
	cjne a,QKEY,8f
	inc r2
	sjmp 7f
8:
	jnc 7f
	mov r2,#0
7:
	mov a,Q
	jz 9f
	dec Q
9:
	mov a,r2
	add a,#0x30
	lcall .Fout
	lcall .Fdeccn
	sjmp .Floop

.Fexp:
	lcall .Fise
	jnz .Ftail
	lcall .Fgetc
	lcall .Fout
	mov a,QTOP
	mov r2,#0x2b
	add a,#56		! - 200
	jc 1f
	cpl a
	inc a
	mov r2,#0x2d
1:
	mov QTOP,a
	mov a,r2
	lcall .Fout
	mov a,QTOP
	mov BREG,#10
	div ab
	mov QTOP,BREG
	add a,#0x30
	lcall .Fout
	mov a,QTOP
	add a,#0x30
	lcall .Fout

.Ftail:
	lcall .Fgetfl
	jnb ACC+0,2f
	mov a,#0x20
	lcall .Fpad
2:
	mov r0,#0x4f		! restore the pool
3:
	pop ACC
	mov @r0,a
	dec r0
	cjne r0,#0x3f,3b
	ret

! Rounds CN (at least 1) digits from QTOP: UP, CY, and QKEY: if UP, the
! q of the last digit that is not 9 (255: none, then CY); else the q of
! the last nonzero digit (255: none).
.Fscan:
	mov Q,QTOP
	mov L9,#255
	mov NZ,#255
1:
	lcall .Fdigit
	mov LD,a
	cjne a,#9,2f
	sjmp 3f
2:
	mov L9,Q
3:
	jz 4f
	mov NZ,Q
4:
	mov a,Q
	jz 5f
	dec Q
5:
	lcall .Fdeccn
	jnz 1b
	lcall .Fdigit		! the next digit: up above 5, or at 5 with
	cjne a,#5,6f		! more below it, or after an odd digit
	lcall .Frem
	jnz 7f
	mov a,LD
	rrc a
	sjmp 8f
6:
	cpl c
	sjmp 8f
7:
	setb c
8:
	clr a
	rlc a
	mov UP,a
	mov QKEY,NZ
	mov CY,#0
	jz 9f
	mov QKEY,L9
	mov a,L9
	inc a
	jnz 9f
	inc CY
9:
	ret

! The digit at Q in A. Uses R0..R7, B, DPTR.
.Fdigit:
	mov a,Q
	cjne a,#51,1f
1:
	jc 7f
	add a,#56		! - 200
	jnc 2f
	ljmp .Fnib		! an integer digit
2:
	mov a,GQ		! the fraction's: the last one again, or
	inc a			! from the start if the pass went back up,
	cjne a,Q,3f		! else on to Q, two digits at a time while
	mov a,LDIG		! both are passed over
	ret
3:
	jnc 4f
	lcall .Freset
4:
	mov a,GQ
	clr c
	subb a,Q
	mov r7,a
	subb a,#2
	jc 5f
	mov a,#100
	lcall .Fmul
	dec GQ
	dec GQ
	sjmp 4b
5:
	mov a,#10
	lcall .Fmul
	dec GQ
	mov LDIG,a
	mov a,r7
	jnz 4b
	mov a,LDIG
	ret
7:
	clr a
	ret

! A nonzero if a digit below Q's is. Uses R0..R7, B, DPTR.
.Frem:
	mov r4,#0
	mov a,Q
	add a,#56
	jnc 5f			! below the point: the fraction that is left
	mov a,GQ		! else the integer digits below and all
	cjne a,#199,1f		! the fraction
	sjmp 2f
1:
	lcall .Freset
2:
	mov a,Q
	add a,#56
	mov r3,a
3:
	mov a,r3
	jz 5f
	dec r3
	mov a,r3
	lcall .Fnib
	orl 0x04,a
	sjmp 3b
5:
	lcall .Ffrac
	jz 7f
6:
	movx a,@dptr
	orl 0x04,a
	inc dptr
	djnz r2,6b
7:
	mov a,r4
	ret

! Integer digit A (from units) in A. Uses B, DPTR.
.Fnib:
	lcall .Fadr
	movx a,@dptr
	mov BREG,#10
	jc 1f
	div ab
	mov a,BREG
	ret
1:
	div ab
	ret

! DPTR := _doprnt_buf + A / 2, C := A odd. Uses B.
.Fadr:
	mov BREG,a
	clr c
	rrc a
	mov dptr,#__doprnt_buf
	add a,DPL
	mov DPL,a
	clr a
	addc a,DPH
	mov DPH,a
	mov a,BREG
	rrc a
	ret

! DPTR := the fraction's first byte, A R2 := KB.
.Ffrac:
	mov dptr,#__doprnt_buf+20
	mov a,DPL
	clr c
	subb a,KB
	mov DPL,a
	jnc 1f
	dec DPH
1:
	mov a,KB
	mov r2,a
	ret

! The integer part's digits and the fraction to _doprnt_buf, Q := 200 +
! the top digit's position. Uses R0..R7, B, DPTR.
.Fsetup:
	lcall .Freset
	mov TOP,#NB+19
	mov Q,#199
1:
	inc Q
	lcall .Fdiv10
	mov r7,a
	mov a,Q
	add a,#56
	lcall .Fadr
	mov a,r7
	jnc 2f
	mov BREG,#10		! the tens of a byte
	mul ab
	mov r7,a
	movx a,@dptr
	add a,r7
2:
	movx @dptr,a
	mov a,r2
	jnz 1b
	ret

! The fraction from v again: KB, its bytes to _doprnt_buf, GQ := 199.
! Uses R0..R7, DPTR.
.Freset:
	lcall .Fload
	mov a,BPA
	clr c
	subb a,#NB
	mov KB,a
	lcall .Ffrac
	mov r0,#NB
	mov FT,#0
	sjmp 2f
1:
	mov a,@r0
	movx @dptr,a
	inc r0
	inc dptr
	jz 2f
	mov a,r0
	clr c
	subb a,#NB
	mov FT,a
2:
	mov a,r0
	cjne a,BPA,1b
	mov GQ,#199
	ret

! NB := |v|, BPA. Uses R0..R7.
.Fload:
	mov r0,#NB
1:
	mov @r0,#0
	inc r0
	cjne r0,#NB+20,1b
	lcall .Funpack
	jz 2f
	orl 0x06,#0x80		! the hidden bit
	sjmp 3f
2:
	inc a			! subnormal: the exponent of 1
3:
	mov r7,#0
	mov r3,#NB
	clr c
	subb a,#150		! m * 2^(E - 150)
	jnc 5f
4:
	inc r3			! a byte below the point for each 8 bits
	add a,#8
	jnc 4b
5:
	mov BPA,r3
	mov r1,a		! m's bit position in NB
	anl a,#7
	mov r2,a
	inc r2
	sjmp 7f
6:
	clr c
	mov a,r4
	rlc a
	mov r4,a
	mov a,r5
	rlc a
	mov r5,a
	mov a,r6
	rlc a
	mov r6,a
	mov a,r7
	rlc a
	mov r7,a
7:
	djnz r2,6b
	mov a,r1
	swap a
	rl a
	anl a,#0x1f
	add a,#NB
	mov r0,a
	mov @r0,0x04
	inc r0
	mov @r0,0x05
	inc r0
	mov @r0,0x06
	inc r0
	mov @r0,0x07
	ret

! R4..R6 := v's 23 mantissa bits, A := its exponent (v without sign).
.Funpack:
	mov dptr,#__doprnt_buf+20
	movx a,@dptr
	mov r4,a
	inc dptr
	movx a,@dptr
	mov r5,a
	inc dptr
	movx a,@dptr
	mov r6,a
	rlc a
	inc dptr
	movx a,@dptr
	rlc a
	anl 0x06,#0x7f
	ret

! The fraction times A (10 or 100): the digits out of it in A. Its bytes
! above FT are 0: a carry out of FT's goes into the next, and the
! digits are 0 until FT is KB. Uses R1..R3 B DPTR.
.Fmul:
	mov r3,a
	lcall .Ffrac
	mov r1,#0
	mov a,FT
	jz 2f
	mov r2,a
1:
	movx a,@dptr
	mov BREG,r3
	mul ab
	add a,r1
	movx @dptr,a
	clr a
	addc a,BREG
	mov r1,a
	inc dptr
	djnz r2,1b
	mov a,FT
	cjne a,KB,3f
2:
	mov a,r1
	ret
3:
	mov a,r1
	jz 2b
	movx @dptr,a
	inc FT
	clr a
	ret

! The integer part (TOP down to BPA) by 10: the remainder in A; R2
! nonzero if the quotient is. Uses R0 R1 B.
.Fdiv10:
	mov r0,TOP		! past the zero bytes on top
	mov a,@r0
	jnz 1f
	mov a,r0
	cjne a,BPA,2f
	sjmp 1f
2:
	dec TOP
	sjmp .Fdiv10
1:
	mov r1,#0
	mov r2,#0
1:
	mov a,@r0		! a nibble at a time: (r << 4 | x >> 4) / 10
	anl a,#0xf0
	orl a,r1
	swap a
	mov BREG,#10
	div ab
	swap a
	xch a,@r0
	anl a,#0x0f
	xch a,BREG
	swap a
	orl a,BREG
	mov BREG,#10
	div ab
	orl a,@r0
	mov @r0,a
	orl 0x02,a
	mov r1,BREG
	mov a,r0
	dec r0
	cjne a,BPA,1b
	mov a,r1
	ret

! PH:PL -= A, sign-extended.
.Fsubp:
	mov r2,a
	rlc a
	subb a,ACC
	mov r3,a
	mov a,PL
	clr c
	subb a,r2
	mov PL,a
	mov a,PH
	subb a,r3
	mov PH,a
	ret

! A PADH:PADL times A.
.Fpad:
	mov CHR,a
1:
	mov a,PADL
	orl a,PADH
	jz 3f
	mov a,PADL
	jnz 2f
	dec PADH
2:
	dec PADL
	mov a,CHR
	lcall .Fout
	sjmp 1b
3:
	ret

! CN -= 1; then A nonzero if CN is.
.Fdeccn:
	mov a,CNL
	jnz 1f
	dec CNH
1:
	dec CNL
.Ftstcn:
	mov a,CNL
	orl a,CNH
	ret

! A zero if the conversion is %e or %E.
.Fise:
	lcall .Fgetc
	orl a,#0x20
	xrl a,#0x65
	ret

.Fgetfl:
	mov dptr,#__doprnt_buf+29
	sjmp 1f
.Fgetc:
	mov dptr,#__doprnt_buf+28
1:
	movx a,@dptr
	ret

.Fout:
	push GQ
	push KB
	push FT
	mov r6,a
	mov r7,#0
	lcall .R2__doprnt_out
	pop FT
	pop KB
	pop GQ
	ret

.Fstr:
	.ascii "infINFnanNAN"
