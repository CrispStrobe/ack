.sect .text; .sect .rom; .sect .data; .sect .bss; .sect .text
.sect .text
.define mlu4~
.extern save~,retu~
! $Id$

mlu4~:
	jsr	pc,save~
	mov	02(sp),r0	! x low
	mov	06(sp),r3	! y low
	mul	r3,r0		! r0 = high, r1 = low of signed x0*y0
	tst	r3
	bge	1f
	add	02(sp),r0	! y0 was a negative int16: add x0 to high
1:	mov	02(sp),r3
	tst	r3
	bge	2f
	add	06(sp),r0	! x0 was a negative int16: add y0 to high
2:	mov	02(sp),r2
	mul	04(sp),r2	! x0 * y1: low word in r3
	add	r3,r0
	mov	06(sp),r2
	mul	(sp),r2		! y0 * x1: low word in r3
	add	r3,r0
	add	$010,sp
	jmp	retu~
