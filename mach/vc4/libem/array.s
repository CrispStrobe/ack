#
/* VideoCore IV EM arrays. See Copyright in the ACK root. */
#include "videocore.h"

.sect .text
.define .aar4stack, .lar4stack, .sar4stack
.aar4stack:
	! Stack: descriptor, signed index, base. Pointers are relative to gp.
	ld r0, (sp)
	ld r1, 4(sp)
	ld r2, 8(sp)
	add sp, #12
	add r0, gp
	ld r3, (r0)
	b.lt r1, r3, bounds
	sub r1, r3
	ld r4, 4(r0)
	b.hi r1, r4, bounds_adjusted
address:
	ld r3, 8(r0)
	mul r1, r3
	add r0, r2, r1
	b lr
bounds:
	sub r1, r3
bounds_adjusted:
	! A returning/ignored EARRAY resumes the specified address calculation.
	push lr
	push r0
	mov r0, #0
	push r0
	bl .trap
	pop r0
	ld lr, (sp)
	add sp, #4
	b address

.lar4stack:
	mov r14, lr
	bl .aar4stack
	mov lr, r14
	! A dynamic element can be larger than one register. Leave its bytes
	! on the EM stack, zero-extending subword loads to a complete word.
	push r0
	mov r0, r3
	push r0
	b .los

.sar4stack:
	mov r14, lr
	bl .aar4stack
	mov lr, r14
	push r0
	mov r0, r3
	push r0
	b .sts
