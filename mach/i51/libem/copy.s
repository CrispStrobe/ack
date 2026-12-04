#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Block operations on xdata: loi/sti of any size, dup, exg, zer, blm.

.define .xcopy, .loin, .loi2, .loi4, .stin, .sti2, .sti4
.define .dupn, .dup2, .dup4, .exgn, .exg2, .exg4, .zern, .zer2, .zer4, .blm, .blmf
.define .bcopy

! Copy R2:R3 bytes from .t0:.t1 to .t2:.t3, lowest address first.
.xcopy:
	mov a,r2
	orl a,r3
	jz 3f
	mov a,r2		! R3 rounds up: DJNZ R2 then R3
	jz 1f
	inc r3
1:
#ifdef DUALDPTR
	mov DPL,.t2		! the destination in the other data pointer
	mov DPH,.t3
	xrl AUXR1,#1
	mov DPL,.t0
	mov DPH,.t1
2:
	movx a,@dptr
	inc dptr
	xrl AUXR1,#1
	movx @dptr,a
	inc dptr
	xrl AUXR1,#1
	djnz r2,2b
	djnz r3,2b
	xrl AUXR1,#1		! (as before: DPTR past the destination)
#else
	mov DPL,.t0
	mov DPH,.t1
	movx a,@dptr
	inc dptr
	mov .t0,DPL
	mov .t1,DPH
	mov DPL,.t2
	mov DPH,.t3
	movx @dptr,a
	inc dptr
	mov .t2,DPL
	mov .t3,DPH
	djnz r2,1b
	djnz r3,1b
#endif
3:
	ret

! Byte address R6:R7 in the SFR window (0xFF80..0xFFFF)? SFRs are not
! indirectly addressable: only constant addresses reach them (be), so
! trap EMEMFLT here instead of touching xdata. Keeps R2..R7. With the
! code window (cwin.s) this checks stores only, and traps from 0x8000.
EMEMFLT = 21
.sfrwin:
	mov a,r7
#ifdef __I51_CODEWIN
	jnb ACC7,1f
#else
	cjne a,#0xff,1f
	mov a,r6
	jnb ACC7,1f
#endif
	mov r6,#EMEMFLT
	mov r7,#0
	ljmp .trapu
1:
	ret

! SP -= R2:R3; .t2:.t3 := SP.
.spsub:
	clr c
	mov a,.spl
	subb a,r2
	mov .spl,a
	mov .t2,a
	mov a,.sph
	subb a,r3
	mov .sph,a
	mov .t3,a
	ret

.loi2:
	lcall .pop16		! the address (HIN: from R6:R7)
#ifdef __I51_CODEWIN
	mov DPL,r6
	mov DPH,r7
	lcall .cwchk		! the code window: read a copy (cwin.s)
#else
	lcall .sfrwin		! the SFR window traps, as for .loin
	mov DPL,r6
	mov DPH,r7
#endif
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
	ljmp .push16		! HOUT: the word stays in R6:R7
.loi4:
	mov dptr,#4
! Pop an address, push the DPTR bytes there (1 byte: zero-extended word).
.loin:
	mov r2,DPL
	mov r3,DPH
	lcall .pop16
	mov a,r3
	jnz 1f
	mov a,r2
	cjne a,#1,1f
#ifdef __I51_CODEWIN
	mov DPL,r6
	mov DPH,r7
	lcall .cwchk
#else
	lcall .sfrwin
	mov DPL,r6
	mov DPH,r7
#endif
	movx a,@dptr
	mov r6,a
	mov r7,#0
	ljmp .push16
1:
	mov .t0,r6
	mov .t1,r7
	lcall .spsub
#ifdef __I51_CODEWIN
	ljmp .xcopyp		! the source may be in the code window
#else
	ljmp .xcopy
#endif

.sti2:
	mov dptr,#2
	sjmp .stin
.sti4:
	mov dptr,#4
! Pop an address, then store the DPTR bytes from the stack there.
.stin:
	mov r2,DPL
	mov r3,DPH
	lcall .pop16
	mov .t2,r6
	mov .t3,r7
	mov a,r3
	jnz 1f
	mov a,r2
	cjne a,#1,1f
	mov a,.t2
	mov r6,a
	mov a,.t3
	mov r7,a
	lcall .sfrwin
	lcall .pop16
	mov DPL,.t2
	mov DPH,.t3
	mov a,r6
	movx @dptr,a
	ret
1:
	mov .t0,.spl
	mov .t1,.sph
	mov a,.spl
	add a,r2
	mov .spl,a
	mov a,.sph
	addc a,r3
	mov .sph,a
	ljmp .xcopy

.dup2:
	mov dptr,#2
	sjmp .dupn
.dup4:
	mov dptr,#4
.dupn:
	mov r2,DPL
	mov r3,DPH
	mov .t0,.spl
	mov .t1,.sph
	lcall .spsub
	ljmp .xcopy

.exg2:
	mov dptr,#2
	sjmp .exgn
.exg4:
	mov dptr,#4
! Exchange the top two groups of DPTR bytes (at most 255).
.exgn:
	mov r2,DPL
	mov .t0,.spl
	mov .t1,.sph
	mov a,.spl
	add a,r2
	mov .t2,a
	mov a,.sph
	addc a,#0
	mov .t3,a
1:
	mov a,r2
	jz 2f
	mov DPL,.t0
	mov DPH,.t1
	movx a,@dptr
	mov r4,a
	mov DPL,.t2
	mov DPH,.t3
	movx a,@dptr
	mov r5,a
	mov a,r4
	movx @dptr,a
	inc dptr
	mov .t2,DPL
	mov .t3,DPH
	mov DPL,.t0
	mov DPH,.t1
	mov a,r5
	movx @dptr,a
	inc dptr
	mov .t0,DPL
	mov .t1,DPH
	dec r2
	sjmp 1b
2:
	ret

.zer2:
	mov dptr,#2
	sjmp .zern
.zer4:
	mov dptr,#4
! Push DPTR zero bytes.
.zern:
	mov r2,DPL
	mov r3,DPH
	lcall .spsub
	mov DPL,.t2
	mov DPH,.t3
1:
	mov a,r2
	orl a,r3
	jz 2f
	clr a
	movx @dptr,a
	inc dptr
	mov a,r2
	jnz 3f
	dec r3
3:
	dec r2
	sjmp 1b
2:
	ret

! The same as .blm for areas that cannot overlap (be: a copy from a data
! label to a local or to another label): forwards only.
.blmf:
	mov r2,DPL
	mov r3,DPH
	lcall .pop16
	mov .t2,r6
	mov .t3,r7
	lcall .pop16
	mov .t0,r6
	mov .t1,r7
#ifdef __I51_CODEWIN
	ljmp .xcopyp		! the source may be in the code window
#else
	ljmp .xcopy
#endif

! Copy R1 bytes (1 to 255) from DPTR to R2:R3, forwards (be: a short blm
! from a data label). The two pointers trade places around each byte.
.bcopy:
#ifdef DUALDPTR
	xrl AUXR1,#1		! the destination in the other data pointer
	mov DPL,r2
	mov DPH,r3
	xrl AUXR1,#1
1:
	movx a,@dptr
	inc dptr
	xrl AUXR1,#1
	movx @dptr,a
	inc dptr
	xrl AUXR1,#1
	djnz r1,1b
#else
	movx a,@dptr
	inc dptr
	xch a,r2
	xch a,DPL
	xch a,r2
	xch a,r3
	xch a,DPH
	xch a,r3
	movx @dptr,a
	inc dptr
	mov a,r2
	xch a,DPL
	mov r2,a
	mov a,r3
	xch a,DPH
	mov r3,a
	djnz r1,.bcopy
#endif
	ret

! Pop destination, pop source, move DPTR bytes; the areas may overlap.
.blm:
	mov r2,DPL
	mov r3,DPH
	lcall .pop16
	mov .t2,r6
	mov .t3,r7
	lcall .pop16
	mov .t0,r6
	mov .t1,r7
	clr c
	mov a,.t0
	subb a,.t2
	mov a,.t1
	subb a,.t3
	jnc 1f			! source >= destination: forwards
	! Backwards: copy byte n-1 first.
2:
	mov a,r2
	orl a,r3
	jz 4f
	mov a,r2
	jnz 3f
	dec r3
3:
	dec r2
	mov a,.t0
	add a,r2
	mov DPL,a
	mov a,.t1
	addc a,r3
	mov DPH,a
	movx a,@dptr
	mov BREG,a
	mov a,.t2
	add a,r2
	mov DPL,a
	mov a,.t3
	addc a,r3
	mov DPH,a
	mov a,BREG
	movx @dptr,a
	sjmp 2b
4:
	ret
1:
#ifdef __I51_CODEWIN
	ljmp .xcopyp		! the source may be in the code window
#else
	ljmp .xcopy
#endif
