#
#include "../../../mach/i51/libem/i51.h"

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define __flush, .R2__flush, .R4__flush, .R6__flush
.extern .R6_write, .pushab, .calldptr, .asp2

! EM22 struct file offsets (lang/pc/include/pc_file.h).
FLAGS_HI = 3
COUNT = 10
BUFFER = 14
DRVBIT_IN_ACC = 0xe2

! _flush(f), for the UART file runtime. R6:R7 holds f at the register
! entries. The stack entry leaves its argument for the caller to remove.
__flush:
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
.R2__flush:
.R4__flush:
.R6__flush:
	! R4:R5 = f->bufadr. Reset f->ptr even when there are no bytes to flush.
	mov a,r6
	add a,#BUFFER
	mov r4,a
	mov a,r7
	addc a,#0
	mov r5,a
	mov DPL,r6
	mov DPH,r7
	mov a,r4
	movx @dptr,a
	inc dptr
	mov a,r5
	movx @dptr,a

	! Read count and buflen. R2:R3 receives buflen - count.
	mov a,#COUNT
	lcall .flush_field
	movx a,@dptr
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a
	inc dptr
	movx a,@dptr
	mov r0,a
	clr c
	subb a,r2
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r1,a
	subb a,r3
	mov r3,a
	jb ACC7,.flush_done
	orl a,r2
	jz .flush_done

	mov a,#COUNT
	lcall .flush_field
	mov a,r0
	movx @dptr,a
	inc dptr
	mov a,r1
	movx @dptr,a

	! Ordinary files tail-call write(fd, bufadr, n).
	mov a,#FLAGS_HI
	lcall .flush_field
	movx a,@dptr
	jb DRVBIT_IN_ACC,.flush_driver
	inc dptr
	inc dptr
	inc dptr
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
	ljmp .R6_write

.flush_driver:
	! A driver has a one-byte buffer and a callback in fname.
	inc dptr
	movx a,@dptr
	mov r0,a
	inc dptr
	movx a,@dptr
	mov r1,a
	mov DPL,r4
	mov DPH,r5
	movx a,@dptr
	mov BREG,#0
	lcall .pushab
	mov DPL,r0
	mov DPH,r1
	lcall .calldptr
	ljmp .asp2

.flush_field:
	add a,r6
	mov DPL,a
	mov a,r7
	addc a,#0
	mov DPH,a
.flush_done:
	ret
