#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Monitor calls (EM mon), as in util/emvm: exit, read, write on the
! console, and the few others the language runtimes make. The platform
! provides .putc (A), .getc (-> A) and .exit (A = status).

.define .mon, .mexit, .mwrite, .mread
.define _write, _read, __exit
.define .R4_write, .R4_read, .R6_write, .R6_read

.mon:
	lcall .pop16
	mov a,r6
	cjne a,#1,1f
	lcall .pop16		! exit(status)
	mov a,r6
	ljmp .exit
1:
	cjne a,#4,2f
	ljmp .mwrite
2:
	cjne a,#3,3f
	ljmp .mread
3:
	cjne a,#6,4f
	lcall .pop16		! close(fd): fine
	sjmp .ok
4:
	cjne a,#20,5f
	mov r6,#1		! getpid()
	mov r7,#0
	lcall .push16
	sjmp .ok
5:
	cjne a,#54,6f
	lcall .pop16		! ioctl(fd, request, arg): ENOTTY
	lcall .pop16
	lcall .pop16
	mov r6,#25
	mov r7,#0
	lcall .push16
	ljmp .push16
6:
	cjne a,#48,7f
	lcall .pop16		! sigtrp(trap, signal): no signals
	lcall .pop16
	mov r6,#0xfe
	mov r7,#0xff
	lcall .push16
	sjmp .ok
7:
	cjne a,#35,8f
	lcall .popdptr		! ftime(timeb *): time 0
	mov r2,#10
	clr a
9:
	movx @dptr,a
	inc dptr
	djnz r2,9b
	sjmp .ok
8:
	mov r6,#EBADMON
	mov r7,#0
	ljmp .trapu

.ok:
	mov r6,#0
	mov r7,#0
	ljmp .push16

! exit(status), called directly by mach/i51/be for "loc 1; mon", as are
! .mwrite (4) and .mread (3): a program links only the calls it makes.
.mexit:
	lcall .pop16
	mov a,r6
	ljmp .exit

! write(fd, buf, n): fd 1 and 2 go to .putc.
.mwrite:
	lcall .pop16		! fd (not checked further)
	lcall .pop16
	mov .t0,r6		! buf
	mov .t1,r7
	lcall .pop16
	mov .t2,r6		! n
	mov .t3,r7
	mov .t4,r6
	mov .t5,r7
1:
	mov a,.t4
	orl a,.t5
	jz 2f
	mov DPL,.t0
	mov DPH,.t1
#ifdef __I51_CODEWIN
	lcall .rdb
#else
	movx a,@dptr
#endif
	inc dptr
	mov .t0,DPL
	mov .t1,DPH
	lcall .putc
	mov a,.t4
	jnz 3f
	dec .t5
3:
	dec .t4
	sjmp 1b
2:
	mov r6,.t2
	mov r7,.t3
	lcall .push16
	mov r6,#0		! .ok, inline: it lives with .mon
	mov r7,#0
	ljmp .push16

! read(fd, buf, n): up to n bytes from .getc, ending after a newline.
.mread:
	lcall .pop16
	lcall .pop16
	mov .t0,r6
	mov .t1,r7
	lcall .pop16
	mov .t4,r6		! remaining
	mov .t5,r7
	mov .t2,#0		! count
	mov .t3,#0
1:
	mov a,.t4
	orl a,.t5
	jz 2f
	lcall .getc
	mov DPL,.t0
	mov DPH,.t1
	movx @dptr,a
	inc dptr
	mov .t0,DPL
	mov .t1,DPH
	mov r2,a
	inc .t2
	mov a,.t2
	jnz 4f
	inc .t3
4:
	mov a,.t4
	jnz 3f
	dec .t5
3:
	dec .t4
	mov a,r2
	cjne a,#10,1b
2:
	mov r6,.t2
	mov r7,.t3
	lcall .push16
	mov r6,#0		! .ok, inline: it lives with .mon
	mov r7,#0
	ljmp .push16

! The system calls write, read and _exit themselves, for every i51
! platform's libsys (which leaves out plat/em/libsys's EM versions of
! them: those copy the arguments again and call .mwrite and friends).
! EM calling convention: the arguments on the EM stack, the first on
! top; a result in .fra. Every fd is the console, as in .mwrite.

! write(fd, buf, n) -> n. The register entries (mach/i51/README, section
! 4) take fd in R6:R7 and buf in R4:R5; n in R2:R3 (.R6_write) or at the
! EM SP (.R4_write).
_write:
	mov DPL,.spl
	mov DPH,.sph
	inc dptr
	inc dptr		! past fd
	movx a,@dptr
	mov r4,a		! buf
	inc dptr
	movx a,@dptr
	mov r5,a
	inc dptr
	ljmp .wrn

.R4_write:
	mov DPL,.spl
	mov DPH,.sph
.wrn:				! DPTR at n
	movx a,@dptr
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a
	ljmp .R6_write

.R6_write:
	mov .fra,r2		! n, also the result
	mov .fra+1,r3
	mov a,r2		! R2 the bytes of the first pass, R3 the passes
	jz 3f
	inc r3
1:
	mov DPL,r4
	mov DPH,r5
#ifdef __I51_CODEWIN
	lcall .rdb		! the buffer may be in the code window
#else
	movx a,@dptr
#endif
	inc dptr
	mov r4,DPL
	mov r5,DPH
	lcall .putc
	djnz r2,1b
	djnz r3,1b
3:
	mov a,r3		! (n a multiple of 256: R3 passes; 0: none)
	jnz 1b
	ret

! read(fd, buf, n) -> count: up to n bytes from .getc, ending after a
! newline. The register entries as write's.
_read:
	mov DPL,.spl
	mov DPH,.sph
	inc dptr
	inc dptr		! past fd
	movx a,@dptr
	mov r4,a		! buf
	inc dptr
	movx a,@dptr
	mov r5,a
	inc dptr
	ljmp .rdn

.R4_read:
	mov DPL,.spl
	mov DPH,.sph
.rdn:				! DPTR at n
	movx a,@dptr
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a
	ljmp .R6_read

.R6_read:
	mov r6,#0		! count; R2:R3 the bytes remaining
	mov r7,#0
1:
	mov a,r2
	orl a,r3
	jz 3f
	lcall .getc
	mov r1,a
	mov DPL,r4
	mov DPH,r5
	movx @dptr,a
	inc dptr
	mov r4,DPL
	mov r5,DPH
	inc r6
	cjne r6,#0,4f
	inc r7
4:
	mov a,r2
	jnz 2f
	dec r3
2:
	dec r2
	cjne r1,#10,1b
3:
	mov .fra,r6
	mov .fra+1,r7
	ret

! _exit(status)
__exit:
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	ljmp .exit
