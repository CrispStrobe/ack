#
#include "../../../mach/i51/libem/i51.h"

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define __dflush1, .R2__dflush1, .R4__dflush1, .R6__dflush1
.extern .pushab, .calldptr, .asp2

! Offsets in the EM22 file record (lang/pc/include/pc_file.h).
DRIVER = 4
COUNT = 10
BUFFER = 14

! Flush a one-byte driver file. The stack argument remains for the caller.
__dflush1:
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
.R2__dflush1:
.R4__dflush1:
.R6__dflush1:
	! R4:R5 holds bufadr. Restore ptr even when count indicates an empty buffer.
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

	mov a,#COUNT
	lcall .driver_field
	movx a,@dptr
	mov r2,a
	inc dptr
	movx a,@dptr
	orl a,r2
	jnz .driver_done

	! count was zero. Restore it to one before invoking the callback.
	mov a,DPL
	jnz .count_low
	dec DPH
.count_low:
	dec DPL
	mov a,#1
	movx @dptr,a

	mov a,#DRIVER
	lcall .driver_field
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

.driver_field:
	add a,r6
	mov DPL,a
	mov a,r7
	addc a,#0
	mov DPH,a
.driver_done:
	ret
