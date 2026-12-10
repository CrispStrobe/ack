#
! _vfprintf_putc for the i51 platforms (mach/i51), in place of
! core/printf/vfputc.c: _vfprintf()'s output to a stream, for printf and
! vfprintf. It puts c with __flushbuf (i51/flushbuf.s: putc, as every
! stream is unbuffered) and returns ferror(stream), without a frame.
!
! int _vfprintf_putc(int c): c at .sp (only called through _doprnt_put); the
! result in .fra. _vfprintf_stream is the stream, in this file so that
! printf(), which sets both itself, does not link vfprintf().

.spl = 0x08		! mach/i51/libem/i51.h
.sph = 0x09
.fra = 0x0e
DPL = 0x82
DPH = 0x83
_IOERR = 0x20		! <ack/emufile.h>, in the low byte of _flags
FLAGS = 4		! offset of _flags in struct FILE

.sect .text
.sect .rom
.sect .data
.sect .bss
__vfprintf_stream:
	.space 2
.sect .text

.define __vfprintf_stream, __vfprintf_putc

__vfprintf_putc:
	mov DPL,.spl		! c at .sp, also for write()
	mov DPH,.sph
	mov r0,DPL
	mov r1,DPH
	movx a,@dptr
	mov r6,a
	mov dptr,#__vfprintf_stream
	movx a,@dptr
	mov r4,a
	inc dptr
	movx a,@dptr
	mov r5,a
	lcall .fbw		! i51/flushbuf.s; R7: the stream's _flags
	mov a,r7
	anl a,#_IOERR		! ferror(stream): 0 or 1
	swap a
	rr a
	mov .fra,a
	mov .fra+1,#0
	ret
