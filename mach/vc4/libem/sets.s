#
/* VideoCore IV EM sets. See Copyright in the ACK root. */
#include "videocore.h"

.sect .text
.define .set, .inn, .and, .ior, .xor, .com, .cms
.set:
	! Stack: byte count, bit number. The result replaces both operands.
	ld r0, (sp)
	ld r1, 4(sp)
	add sp, #8
	sub sp, r0
	mov r2, sp
	mov r3, r0
	mov r4, #0
set_clear:
	b.eq r3, #0, set_bit
	stb r4, (r2)
	add r2, #1
	sub r3, #1
	b set_clear
set_bit:
	lsr r2, r1, #3
	b.hs r2, r0, set_error
	and r1, #7
	mov r3, #1
	lsl r3, r1
	add r2, sp
	stb r3, (r2)
	b lr
set_error:
	push lr
	mov r0, #2
	push r0
	bl .trap
	pop pc

.inn:
	! Stack: byte count, bit number, set. Out-of-range bits are absent.
	ld r0, (sp)
	ld r1, 4(sp)
	add sp, #8
	mov r2, sp
	add sp, r0
	lsr r3, r1, #3
	mov r4, #0
	b.hs r3, r0, inn_done
	add r2, r3
	ldb r4, (r2)
	and r1, #7
	lsr r4, r1
	and r4, #1
inn_done:
	mov r0, r4
	push r0
	b lr

.and:
	mov r5, #0
	b binary
.ior:
	mov r5, #1
	b binary
.xor:
	mov r5, #2
binary:
	ld r0, (sp)
	add sp, #4
	mov r1, sp
	add sp, r0
	mov r2, sp
binary_byte:
	b.eq r0, #0, done
	ldb r3, (r1)
	ldb r4, (r2)
	b.eq r5, #0, intersect
	b.eq r5, #1, unite
	eor r3, r4
	b binary_store
intersect:
	and r3, r4
	b binary_store
unite:
	or r3, r4
binary_store:
	stb r3, (r2)
	add r1, #1
	add r2, #1
	sub r0, #1
	b binary_byte

.com:
	ld r0, (sp)
	add sp, #4
	mov r1, sp
com_byte:
	b.eq r0, #0, done
	ldb r2, (r1)
	mvn r2, r2
	stb r2, (r1)
	add r1, #1
	sub r0, #1
	b com_byte
done:
	b lr

.cms:
	! EM block comparison is zero if equal, nonzero otherwise.
	ld r0, (sp)
	add sp, #4
	mov r1, sp
	add sp, r0
	mov r2, sp
	add sp, r0
	mov r5, #0
compare_byte:
	b.eq r0, #0, compare_done
	ldb r3, (r1)
	ldb r4, (r2)
	eor r3, r4
	or r5, r3
	add r1, #1
	add r2, #1
	sub r0, #1
	b compare_byte
compare_done:
	mov r0, r5
	push r0
	b lr
