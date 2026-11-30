#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Comparisons. Results for branches are in A: 0 equal, 1 greater,
! 0xFF less.

.define .tst, .cmpw, .cmi2, .cmu2, .cmi4, .cmu4
.define .tlt, .tle, .teq, .tne, .tge, .tgt

! Pop a word; A = its sign.
.tst:
	lcall .pop16
	mov a,r7
	jb ACC7,2f
	orl a,r6
	jz 1f
	mov a,#1
1:
	ret
2:
	mov a,#0xff
	ret

! Pop b, pop a (signed words); A = sign of a - b.
.cmpw:
	lcall .bin2
	mov a,r7
	xrl a,r3
	jnb ACC7,.ucmp16	! same sign: compare as unsigned
	mov a,r7
	jb ACC7,1f
	mov a,#1
	ret
1:
	mov a,#0xff
	ret

! A = sign of R6:R7 - R2:R3, unsigned.
.ucmp16:
	clr c
	mov a,r6
	subb a,r2
	mov r4,a
	mov a,r7
	subb a,r3
	jc 1f
	orl a,r4
	jz 2f
	mov a,#1
2:
	ret
1:
	mov a,#0xff
	ret

! Push A (0, 1 or 0xFF) as a word: 0, 1 or -1.
.pusha:
	mov r6,a
	mov r7,#0
	cjne a,#0xff,1f
	mov r7,a
1:
	ljmp .push16

.cmi2:
	lcall .cmpw
	sjmp .pusha
.cmu2:
	lcall .bin2
	lcall .ucmp16
	sjmp .pusha

! 32-bit: compare the high words, then the low words unsigned.
.cmi4:
	mov r1,#1
	sjmp .cmp4
.cmu4:
	mov r1,#0
.cmp4:
	lcall .bin4
	mov a,r7
	xrl a,.t7
	jnb ACC7,1f
	cjne r1,#1,1f		! unsigned: plain compare
	mov a,r7
	jb ACC7,4f
	sjmp 3f
1:
	clr c
	mov a,r4
	subb a,.t4
	mov r0,a
	mov a,r5
	subb a,.t5
	orl a,r0
	mov r0,a
	mov a,r6
	subb a,.t6
	orl a,r0
	mov r0,a
	mov a,r7
	subb a,.t7
	jc 4f
	orl a,r0
	jz 2f
3:
	mov a,#1
2:
	sjmp .pusha
4:
	mov a,#0xff
	sjmp .pusha

.bool:
	mov r6,#0
	mov r7,#0
	jnc 1f
	mov r6,#1
1:
	ljmp .push16

! A from .tst is 0, 1 or 0xFF; C := the condition. (No CJNE here: it
! changes C.)
.tlt:
	lcall .tst
	mov c,ACC7
	sjmp .bool
.tge:
	lcall .tst
	mov c,ACC7
	cpl c
	sjmp .bool
.teq:
	lcall .tst
	clr c
	jnz 1f
	setb c
1:
	sjmp .bool
.tne:
	lcall .tst
	setb c
	jnz 1f
	clr c
1:
	sjmp .bool
.tgt:
	lcall .tst
	clr c
	jz 1f
	jb ACC7,1f
	setb c
1:
	sjmp .bool
.tle:
	lcall .tst
	setb c
	jz 1f
	jb ACC7,1f
	clr c
1:
	sjmp .bool
