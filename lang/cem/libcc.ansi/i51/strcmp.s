#
! strcmp for the i51 platforms (mach/i51), in place of core/string/
! strcmp.c, which compiles to about 190 bytes there.
!
! int strcmp(const char* s1, const char* s2): the arguments on the EM
! stack (s1 at .sp), the result in .fra: the difference of the first
! bytes that differ, as unsigned chars, or 0. With the code window
! (__I51_CODEWIN, mach/i51/README) a pointer may name code memory, and
! the bytes are read with .rdb (mach/i51/libem/cwin.s); elsewhere with
! MOVX, unchecked like the rest of the library (ack -LIB).

.spl = 0x08		! mach/i51/libem/i51.h
.sph = 0x09
.fra = 0x0e
DPL = 0x82
DPH = 0x83

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define _strcmp, .R4_strcmp, .R6_strcmp

! The register entries (mach/i51/README, section 4): s1 in R6:R7, s2 in
! R4:R5 (and R2:R3, unread, for .R6_).
.R4_strcmp:
.R6_strcmp:
	mov 0x02,r6
	mov 0x03,r7
	sjmp 1f

_strcmp:
	mov DPL,.spl		! s1 in R2:R3, s2 in R4:R5
	mov DPH,.sph
	movx a,@dptr
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a
	inc dptr
	movx a,@dptr
	mov r4,a
	inc dptr
	movx a,@dptr
	mov r5,a
1:
	mov DPL,r2		! R6 := *s1++
	mov DPH,r3
#ifdef __I51_CODEWIN
	lcall .rdb
#else
	movx a,@dptr
#endif
	inc dptr
	mov r2,DPL
	mov r3,DPH
	mov r6,a
	mov DPL,r4		! A := *s2++
	mov DPH,r5
#ifdef __I51_CODEWIN
	lcall .rdb
#else
	movx a,@dptr
#endif
	inc dptr
	mov r4,DPL
	mov r5,DPH
	xch a,r6		! A := c1 - c2 (C: borrow)
	clr c
	subb a,r6
	jnz 2f
	cjne r6,#0,1b		! equal and not the end (C stays 0)
2:
	mov .fra,a
	clr a
	subb a,#0		! the high byte: 0 or 0xFF
	mov .fra+1,a
	ret
