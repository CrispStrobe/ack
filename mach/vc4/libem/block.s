#
/* VideoCore IV EM block loads/stores and moves. See Copyright in ACK root. */
#include "videocore.h"

.sect .text
.define .los, .sts, .bls
.los:
	! Stack: size, address. Zero-extend subword results to a full EM word.
	ld r0, (sp)
	ld r1, 4(sp)
	add sp, #8
	add r1, gp
	add r2, r0, #3
	bic r2, #3
	sub sp, r2
	mov r3, sp
	mov r4, #0
clear:
	b.eq r2, #0, load
	stb r4, (r3)
	add r3, #1
	sub r2, #1
	b clear
load:
	mov r3, sp
load_byte:
	b.eq r0, #0, done
	ldb r4, (r1)
	stb r4, (r3)
	add r1, #1
	add r3, #1
	sub r0, #1
	b load_byte

.sts:
	! Stack: size, address, value.
	ld r0, (sp)
	ld r1, 4(sp)
	add sp, #8
	add r1, gp
	mov r2, sp
	add r3, r0, #3
	bic r3, #3
	add sp, r3
	b copy

.bls:
	! Stack: size, destination, source. The C memmove argument order and
	! caller stack cleanup differ, so use an EM entry point explicitly.
	ld r0, (sp)
	ld r1, 4(sp)
	ld r2, 8(sp)
	add sp, #12
	add r1, gp
	add r2, gp
copy:
	! Copy backwards when destination lies above source, for overlap safety.
	b.hi r1, r2, backwards
forward:
	b.eq r0, #0, done
	ldb r3, (r2)
	stb r3, (r1)
	add r2, #1
	add r1, #1
	sub r0, #1
	b forward
backwards:
	add r1, r0
	add r2, r0
backward_byte:
	b.eq r0, #0, done
	sub r1, #1
	sub r2, #1
	ldb r3, (r2)
	stb r3, (r1)
	sub r0, #1
	b backward_byte
done:
	b lr
