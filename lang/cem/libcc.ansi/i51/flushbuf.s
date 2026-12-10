#
! __flushbuf for the i51 platforms (mach/i51), in place of the unbuffered
! one of sys/stdio/flushbuf.c (every i51 platform has
! ACKCONF_WANT_STDIO_BUFFERING 0): putc, fputc, puts and printf put every
! character through it. The same tests and the same result without a
! frame: the character goes to write() through its register entry
! (.R6_write) from where it is in xdata, so that a program defining
! write() still gets every character.
!
! int __flushbuf(int c, FILE* stream): c at .sp, stream above it; the
! result in .fra: c as an unsigned char, or EOF (-1) if the stream is not
! for writing, is closed (fd < 0) or is reading and not at its end, or if
! write() does not write the byte (then _IOERR is set).

.spl = 0x08		! mach/i51/libem/i51.h
.sph = 0x09
.fra = 0x0e
DPL = 0x82
DPH = 0x83
ACC1 = 0xe1
ACC4 = 0xe4
ACC7 = 0xe7

! struct FILE (<ack/emufile.h>): _count, _fd, _flags, ... (2 bytes each)
FD = 2
_IOWRITE = 0x02		! in the low byte of _flags
_IOEOF = 0x10
_IOERR = 0x20
_IOREADING = 0x80
_IOWRITING = 0x01	! 0x100, in the high byte

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define ___flushbuf, .R4___flushbuf, .R6___flushbuf, .fbw

___flushbuf:
	mov DPL,.spl		! c at .sp, also for write()
	mov DPH,.sph
	mov r0,DPL
	mov r1,DPH
	movx a,@dptr
	mov r6,a
	inc dptr
	inc dptr
	movx a,@dptr
	mov r4,a
	inc dptr
	movx a,@dptr
	mov r5,a
	sjmp .fbw

! The register entries (mach/i51/README, section 4): c in R6:R7, stream
! in R4:R5 (and R2:R3, unread, for .R6_). c goes to a byte below the EM
! stack, for write().
.R4___flushbuf:
.R6___flushbuf:
	mov a,.spl
	add a,#0xff
	mov .spl,a
	mov r0,a
	jc 1f
	dec .sph
1:
	mov r1,.sph
	mov DPL,r0
	mov DPH,r1
	mov a,r6
	movx @dptr,a
	lcall .fbw
	inc .spl		! drop it
	mov a,.spl
	jnz 2f
	inc .sph
2:
	ret

! .fbw: __flushbuf(c, stream) with c in R6 and at R0:R1 in xdata, stream
! in R4:R5; the result in .fra, and in R7 the low byte of the stream's
! _flags at the end (for vfputc.s's ferror()). Changes A, DPTR, R0..R7
! and what write() changes.
.fbw:
	mov a,r4
	add a,#FD
	mov DPL,a
	clr a
	addc a,r5
	mov DPH,a
	movx a,@dptr		! fd
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a
	inc dptr
	movx a,@dptr		! _flags
	mov r7,a
	mov a,r3
	jb ACC7,9f		! closed
	mov a,r7
	jnb ACC1,9f		! not for writing
	jnb ACC7,3f		! not reading:
	jb ACC4,3f		! or at its end
	sjmp 9f
3:
	anl a,#0x7f		! ~_IOREADING
	mov r7,a
	movx @dptr,a
	inc dptr
	movx a,@dptr
	orl a,#_IOWRITING
	movx @dptr,a

	push 0x04		! write(fd, &c, 1)
	push 0x05
	push 0x06
	push 0x07
	mov 0x06,r2		! fd in R6:R7, buf in R4:R5, n in R2:R3
	mov 0x07,r3
	mov 0x04,r0
	mov 0x05,r1
	mov r2,#1
	mov r3,#0
	lcall .R6_write
	pop 0x07
	pop 0x06
	pop 0x05
	pop 0x04
	mov a,.fra		! wrote 1 byte?
	dec a
	orl a,.fra+1
	jnz 8f
	mov .fra,r6		! c as an unsigned char
	mov .fra+1,#0
	ret
8:
	mov a,r4		! _IOERR in the low byte of _flags
	add a,#FD+2
	mov DPL,a
	clr a
	addc a,r5
	mov DPH,a
	movx a,@dptr
	orl a,#_IOERR
	movx @dptr,a
	mov r7,a
9:
	mov .fra,#0xff		! EOF
	mov .fra+1,#0xff
	ret
