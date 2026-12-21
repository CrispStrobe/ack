#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Frames, loads and stores, calls. A frame is [args][saved LB, saved
! hardware SP][locals]; LB points at the saved LB.

.define .pro, .retn, .ret2, .ret4, .lfrn, .lfr2, .lfr4, .asp, .asp2, .asp4, .asp6, .aspa
.define .lol, .stl, .ldl, .sdl, .lal, .lil, .sil, .loe, .ste, .lde, .sde
.define .lof, .stf, .ldf, .sdf, .adp, .inl, .del, .ine, .dee, .zrl, .zre
.define .inc, .dec, .lor0, .lor1, .lor2, .str0, .str1, .str2
.define .lxl, .lxa, .lpb, .dch, .cai, .calldptr, .gto, .unwind
.define .prop, .poolld, .unwp, .ldi4, .sdi4
.define .ldlr, .sdlr, .ldlb, .sdlb, .frar, .lfrr
.define .sfarg, .sfargi

! Procedure entry; DPTR = size of locals. .prop, for the variable pool
! of mach/i51/be (doc/I51-REGALLOC.md, R4), also saves R1 bytes of idata
! from POOL at the bottom of the new frame (the new SP); .poolld restores
! them from LB + DPTR, and .unwp does that and unwinds the frame.
.pro:
	mov r1,#0
.prop:
	mov r2,DPL
	mov r3,DPH
	mov a,.spl		! the 4-byte header in one go: [saved LB][saved SP]
	add a,#0xfc		! at SP - 4, the new LB
	mov DPL,a
	mov a,.sph
	addc a,#0xff
	mov DPH,a
	mov a,.lbl
	mov .lbl,DPL
	movx @dptr,a
	inc dptr
	mov a,.lbh
	mov .lbh,DPH
	movx @dptr,a
	inc dptr
	mov a,HSP
	add a,#0xfe		! the body's SP: without .pro's return address
	movx @dptr,a
	inc dptr
	clr a
	movx @dptr,a
	clr c			! SP := LB - locals
	mov a,.lbl
	subb a,r2
	mov .spl,a
	mov a,.lbh
	subb a,r3
	mov .sph,a
	mov a,r1		! the pool slots
	jz 4f
	mov DPL,.spl
	mov DPH,.sph
	mov r0,#POOL
3:
	mov a,@r0
	movx @dptr,a
	inc dptr
	inc r0
	djnz r1,3b
4:
	! Stack overflow: SP must stay above HP + .stkgap (boot.s).
	mov a,.hpl
	add a,#.stkgap
	mov r2,a
	mov a,.hph
	addc a,#0
	mov r3,a
	clr c
	mov a,.spl
	subb a,r2
	mov a,.sph
	subb a,r3
	jc 2f
	! And the hardware stack must not run into the top of idata: the
	! body's SP (HSP - 2) at most HWMAX (libem/i51.h).
	mov a,HSP
	add a,#0xff-HWMAX-2
	jnc 1f
2:
	mov r6,#ESTACK
	mov r7,#0
	ljmp .trapu
1:
	ret

! Unwind the frame: LB and SP as before the procedure's .pro. The
! caller's code follows with RET.
.unwind:
	mov DPL,.lbl
	mov DPH,.lbh
	movx a,@dptr		! saved LB
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
	inc dptr
	inc dptr
	inc dptr		! past the saved SP
	mov .spl,DPL
	mov .sph,DPH
	mov .lbl,r6
	mov .lbh,r7
	ret

! Return DPTR bytes (at most 8) from the top of the stack in .fra,
! then unwind the frame. Not part of .unwind's object: most procedures
! return through .unwind alone (mach/i51/be sets .fra itself).
.ret2:
	mov DPL,.spl		! the common case, without the loop
	mov DPH,.sph
	movx a,@dptr
	mov .fra,a
	inc dptr
	movx a,@dptr
	mov .fra+1,a
	ljmp .unwind
.ret4:
	mov dptr,#4
.retn:
	mov r2,DPL
	mov DPL,.spl
	mov DPH,.sph
	mov r0,#.fra
	mov a,r2
	jz 2f
1:
	movx a,@dptr
	mov @r0,a
	inc dptr
	inc r0
	djnz r2,1b
2:
	ljmp .unwind

.unwp:
	lcall .poolld
	ljmp .unwind
.poolld:
	lcall .lbadd
	mov r0,#POOL
1:
	movx a,@dptr
	mov @r0,a
	inc dptr
	inc r0
	djnz r1,1b
	ret

! The entry of a static variant (mach/i51/be/ovl.h): copy R2 bytes of
! arguments from the EM stack to the procedure's block, in idata at R0
! (.sfargi) or in xdata at DPTR (.sfarg). The EM SP does not move: the
! caller drops the arguments.
.sfargi:
	mov DPL,.spl
	mov DPH,.sph
1:
	movx a,@dptr
	mov @r0,a
	inc dptr
	inc r0
	djnz r2,1b
	ret
.sfarg:
#ifdef DUALDPTR
	xrl AUXR1,#1		! the source in the other data pointer
	mov DPL,.spl
	mov DPH,.sph
2:
	movx a,@dptr
	inc dptr
	xrl AUXR1,#1
	movx @dptr,a
	inc dptr
	xrl AUXR1,#1
	djnz r2,2b
	xrl AUXR1,#1
#else
	mov r4,DPL
	mov r5,DPH
	mov DPL,.spl
	mov DPH,.sph
1:
	movx a,@dptr
	inc dptr
	mov r6,DPL
	mov r7,DPH
	mov DPL,r4
	mov DPH,r5
	movx @dptr,a
	inc dptr
	mov r4,DPL
	mov r5,DPH
	mov DPL,r6
	mov DPH,r7
	djnz r2,1b
#endif
	ret

! lde and sde of a variable in idata (mach/i51/be): R0 = its address.
.ldi4:
	mov a,.spl		! unrolled: the EM SP down by 4
	add a,#0xfc
	mov .spl,a
	mov DPL,a
	mov a,.sph
	addc a,#0xff
	mov .sph,a
	mov DPH,a
	mov a,@r0
	movx @dptr,a
	inc dptr
	inc r0
	mov a,@r0
	movx @dptr,a
	inc dptr
	inc r0
	mov a,@r0
	movx @dptr,a
	inc dptr
	inc r0
	mov a,@r0
	movx @dptr,a
	ret
.sdi4:
	mov DPL,.spl
	mov DPH,.sph
	mov r2,#4
1:
	movx a,@dptr
	mov @r0,a
	inc dptr
	inc r0
	djnz r2,1b
	mov .spl,DPL
	mov .sph,DPH
	ret

! The 4-byte registers of mach/i51/be, R4..R7 and R0..R3 (lowest
! first): a local at frame offset DPTR into them or from them; .fra from
! R4..R7 and back.
.ldlr:
	lcall .lbadd
	ljmp .ld32
.sdlr:
	lcall .lbadd
	ljmp .st32
.ldlb:
	lcall .lbadd
	ljmp .ld32b
.sdlb:
	lcall .lbadd
	ljmp .st32b
.frar:
	mov .fra,r4
	mov .fra+1,r5
	mov .fra+2,r6
	mov .fra+3,r7
	ret
.lfrr:
	mov r4,.fra
	mov r5,.fra+1
	mov r6,.fra+2
	mov r7,.fra+3
	ret

! Push DPTR bytes from .fra (.ldin: from idata at R0).
.lfr2:
	mov r6,.fra		! the common case, without the loop
	mov r7,.fra+1
	ljmp .push16
.lfr4:
	mov dptr,#4
.lfrn:
	mov r0,#.fra
.ldin:
	mov r2,DPL
	clr c
	mov a,.spl
	subb a,r2
	mov .spl,a
	mov DPL,a
	mov a,.sph
	subb a,#0
	mov .sph,a
	mov DPH,a
	mov a,r2
	jz 2f
1:
	mov a,@r0
	movx @dptr,a
	inc dptr
	inc r0
	djnz r2,1b
2:
	ret

! SP += DPTR.
! SP += 2, 4 or 6: one LCALL instead of MOV DPTR + LCALL after most
! calls; SP += A (.aspa) for other sizes below 256.
.asp6:
	mov a,#6
	sjmp .aspa
.asp2:
	mov a,#2
	sjmp .aspa
.asp4:
	mov a,#4
.aspa:
	add a,.spl
	mov .spl,a
	jnc 1f
	inc .sph
1:
	ret

.asp:
	mov a,.spl
	add a,DPL
	mov .spl,a
	mov a,.sph
	addc a,DPH
	mov .sph,a
	ret

.lol:
	mov a,DPL		! LB + offset, inline (M3.9)
	add a,.lbl
	mov DPL,a
	mov a,DPH
	addc a,.lbh
	mov DPH,a
.loe:
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
	inc dptr
	ljmp .push16

.stl:
	mov a,DPL		! LB + offset, inline (M3.9)
	add a,.lbl
	mov DPL,a
	mov a,DPH
	addc a,.lbh
	mov DPH,a
.ste:
	mov r2,DPL
	mov r3,DPH
	lcall .pop16
	mov DPL,r2
	mov DPH,r3
	mov a,r6
	movx @dptr,a
	inc dptr
	mov a,r7
	movx @dptr,a
	inc dptr
	ret

.ldl:
	lcall .lbadd
.lde:
	lcall .ld32
	ljmp .push32

.sdl:
	lcall .lbadd
.sde:
	mov r2,DPL
	mov r3,DPH
	lcall .pop32
	mov DPL,r2
	mov DPH,r3
	ljmp .st32

.lal:
	lcall .lbadd
	ljmp .pushd

.lil:
	lcall .lbadd
	lcall .ld16
	mov DPL,r6
	mov DPH,r7
#ifdef __I51_CODEWIN
	lcall .cwchk		! the code window: read a copy (cwin.s)
#endif
	sjmp .loe

.sil:
	lcall .lbadd
	lcall .ld16
	mov DPL,r6
	mov DPH,r7
	sjmp .ste

! Pop an address; DPTR := address + DPTR.
.offset:
	mov r2,DPL
	mov r3,DPH
	lcall .pop16
	mov a,r6
	add a,r2
	mov DPL,a
	mov a,r7
	addc a,r3
	mov DPH,a
	ret

.lof:
	lcall .offset
#ifdef __I51_CODEWIN
	lcall .cwchk
#endif
	sjmp .loe
.ldf:
	lcall .offset
#ifdef __I51_CODEWIN
	mov a,DPH
	jnb ACC7,1f
	ljmp .cwld32		! 4 bytes from the code window
1:
#endif
	sjmp .lde
.stf:
	lcall .offset
	sjmp .ste
.sdf:
	lcall .offset
	sjmp .sde

.adp:
	lcall .offset
	ljmp .pushd

.inl:
	lcall .lbadd
.ine:
	mov r2,DPL
	mov r3,DPH
	lcall .ld16
	mov a,r6
	add a,#1
	mov r6,a
	mov a,r7
	addc a,#0
	mov r7,a
	mov DPL,r2
	mov DPH,r3
	ljmp .st16

.del:
	lcall .lbadd
.dee:
	mov r2,DPL
	mov r3,DPH
	lcall .ld16
	clr c
	mov a,r6
	subb a,#1
	mov r6,a
	mov a,r7
	subb a,#0
	mov r7,a
	mov DPL,r2
	mov DPH,r3
	ljmp .st16

.zrl:
	lcall .lbadd
.zre:
	clr a
	movx @dptr,a
	inc dptr
	movx @dptr,a
	ret

.inc:
	lcall .pop16
	mov a,r6
	add a,#1
	mov r6,a
	mov a,r7
	addc a,#0
	mov r7,a
	ljmp .push16

.dec:
	lcall .pop16
	clr c
	mov a,r6
	subb a,#1
	mov r6,a
	mov a,r7
	subb a,#0
	mov r7,a
	ljmp .push16

.lor0:
	mov r6,.lbl
	mov r7,.lbh
	ljmp .push16
.lor1:
	mov r6,.spl
	mov r7,.sph
	ljmp .push16
.lor2:
	mov r6,.hpl
	mov r7,.hph
	ljmp .push16

.str0:
	lcall .pop16
	mov .lbl,r6
	mov .lbh,r7
	ret
.str1:
	lcall .pop16
	mov .spl,r6
	mov .sph,r7
	ret
! New heap pointer: below SP - .stkgap, or trap EHEAP.
.str2:
	lcall .pop16
	clr c
	mov a,.spl
	subb a,#.stkgap
	mov r2,a
	mov a,.sph
	subb a,#0
	mov r3,a
	clr c
	mov a,r6
	subb a,r2
	mov a,r7
	subb a,r3
	jc 1f
	mov r6,#EHEAP
	mov r7,#0
	ljmp .trapu
1:
	mov .hpl,r6
	mov .hph,r7
	ret

! LB DPL static levels up; the static link is argument 0, at LB+4.
.lexback:
	mov r2,DPL
	mov r6,.lbl
	mov r7,.lbh
1:
	mov a,r2
	jz 2f
	mov a,r6
	add a,#4
	mov DPL,a
	mov a,r7
	addc a,#0
	mov DPH,a
	lcall .ld16
	dec r2
	sjmp 1b
2:
	ret

.lxl:
	lcall .lexback
	ljmp .push16
.lxa:
	lcall .lexback
	mov a,r6
	add a,#4
	mov r6,a
	mov a,r7
	addc a,#0
	mov r7,a
	ljmp .push16
.lpb:
	mov dptr,#4
	ljmp .adp
.dch:
	lcall .popdptr
	sjmp .loe

! Call the procedure whose address is on the stack.
.cai:
	lcall .popdptr
	clr a
	jmp @a+dptr

! Keep the register entry in its own archive member so it can link without
! the stack entry and its pop helpers.
.calldptr:
	clr a
	jmp @a+dptr

! Non-local goto; DPTR = descriptor (PC, SP, LB).
.gto:
	lcall .ld16
	mov .t0,r6
	mov .t1,r7
	lcall .ld16
	mov .spl,r6
	mov .sph,r7
	lcall .ld16
	mov .lbl,r6
	mov .lbh,r7
	mov DPL,r6
	mov DPH,r7
	inc dptr
	inc dptr
	movx a,@dptr		! the target frame's hardware SP
	mov HSP,a
	mov DPL,.t0
	mov DPH,.t1
	clr a
	jmp @a+dptr
