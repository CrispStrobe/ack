#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Integer conversions: destination size on top, then source size, then
! the value. cii/ciu extend the sign, cui/cuu extend with zeros.

.define .cii, .cuu

.cii:
	setb F0
	sjmp .conv
.cuu:
	clr F0
.conv:
	lcall .pop16
	mov .t0,r6		! destination size
	lcall .pop16
	mov .t1,r6		! source size
	mov a,r6
	cjne a,#4,1f
	lcall .pop32
	sjmp 3f
1:
	lcall .pop16
	mov a,.t1
	cjne a,#1,2f
	mov r7,#0		! from a byte
	jnb F0,2f
	mov a,r6
	jnb ACC7,2f
	mov r7,#0xff
2:
	mov a,r6		! widen R6:R7 to R4..R7
	mov r4,a
	mov a,r7
	mov r5,a
	mov r6,#0
	mov r7,#0
	jnb F0,3f
	jnb ACC7,3f
	mov r6,#0xff
	mov r7,#0xff
3:
	mov a,.t0
	cjne a,#4,4f
	ljmp .push32
4:
	mov a,r4
	mov r6,a
	mov a,r5
	mov r7,a
	mov a,.t0
	cjne a,#1,6f
	mov r7,#0		! to a byte: zero- or sign-extend its low byte
	jnb F0,6f
	mov a,r6
	jnb ACC7,6f
	mov r7,#0xff
6:
	ljmp .push16
