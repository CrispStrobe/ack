#
/* VideoCore IV EM multiword stack operations. See Copyright in ACK root. */
#include "videocore.h"

.sect .text
.define .dus, .exg, .zer, .rck4, .lxl
.lxl:
	! The static link is the first argument of each lexical parent's frame.
	! Keep the walk in a loop: unrolling it in the NCG rewrite window can
	! exceed MAXEMLINES even for ordinary five-level Modula-2 procedures.
	ld r0, (sp)
	add sp, #4
	mov r1, fp
lexical:
	b.eq r0, #0, lexical_done
	ld r1, 8(r1)
	add r1, gp
	sub r0, #1
	b lexical
lexical_done:
	sub r0, r1, gp
	b lr

.dus:
	! Stack: byte count, block. Preserve the original and prepend its copy.
	ld r0, (sp)
	add sp, #4
	mov r1, sp
	sub sp, r0
	mov r2, sp
duplicate:
	b.eq r0, #0, done
	ldb r3, (r1)
	stb r3, (r2)
	add r1, #1
	add r2, #1
	sub r0, #1
	b duplicate

.exg:
	! Stack: size, block B, block A. Exchange equal-size blocks in place.
	ld r0, (sp)
	add sp, #4
	mov r1, sp
	add r2, sp, r0
exchange:
	b.eq r0, #0, done
	ldb r3, (r1)
	ldb r4, (r2)
	stb r4, (r1)
	stb r3, (r2)
	add r1, #1
	add r2, #1
	sub r0, #1
	b exchange

.zer:
	! Stack: byte count. Replace the count with a zeroed block.
	ld r0, (sp)
	add sp, #4
	sub sp, r0
	mov r1, sp
	mov r2, #0
zero:
	b.eq r0, #0, done
	stb r2, (r1)
	add r1, #1
	sub r0, #1
	b zero
done:
	b lr

.rck4:
	! Stack: descriptor, signed value. Preserve the value on return.
	ld r0, (sp)
	add r0, gp
	add sp, #4
	ld r1, (sp)
	ld r2, (r0)
	b.lt r1, r2, range_error
	ld r2, 4(r0)
	b.gt r1, r2, range_error
	b lr
range_error:
	push lr
	mov r0, #1
	push r0
	bl .trap
	pop pc
