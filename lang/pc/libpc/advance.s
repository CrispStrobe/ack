#
#include "../../../mach/i51/libem/i51.h"

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define __outcpt, .R2__outcpt, .R4__outcpt, .R6__outcpt
.extern __pcxfl, __pc_exitfl, .R2__flush

! Word-sized fields in the EM22 file record (lang/pc/include/pc_file.h).
SIZE = 8
COUNT = 10
ELNBIT_IN_ACC = 0xe4

! Advance the output buffer after one component has been stored.
! The register entry takes f in R6:R7. The caller owns the stack argument.
__outcpt:
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
.R2__outcpt:
.R4__outcpt:
.R6__outcpt:
	mov dptr,#__pcxfl
	mov r0,DPL
	mov r1,DPH
	mov dptr,#__pc_exitfl
	mov a,r0
	movx @dptr,a
	inc dptr
	mov a,r1
	movx @dptr,a

	! R2:R3 holds the component size.
	mov a,#SIZE
	lcall .output_field
	movx a,@dptr
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a

	! Advance ptr and clear the end-of-line flag.
	mov DPL,r6
	mov DPH,r7
	movx a,@dptr
	add a,r2
	movx @dptr,a
	inc dptr
	movx a,@dptr
	addc a,r3
	movx @dptr,a
	inc dptr
	inc dptr
	movx a,@dptr
	clr ELNBIT_IN_ACC
	movx @dptr,a

	! The flush entry gets the original file address in R6:R7.
	mov a,#COUNT
	lcall .output_field
	clr c
	movx a,@dptr
	subb a,r2
	mov r4,a
	movx @dptr,a
	inc dptr
	movx a,@dptr
	subb a,r3
	movx @dptr,a
	jb ACC7,.output_flush
	orl a,r4
	jz .output_flush
	ret
.output_flush:
	ljmp .R2__flush

.output_field:
	add a,r6
	mov DPL,a
	mov a,r7
	addc a,#0
	mov DPH,a
	ret
