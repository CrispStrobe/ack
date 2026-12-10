#
! setjmp and longjmp for the i51 platforms (mach/i51), in place of
! core/setjmp/setjmp.e, which compiles to about 180 bytes there and
! copies the buffer with .blm.
!
! int __setjmp(jmp_buf env, int savemask): the front end passes the
! caller's resume address as a third argument (eval.c, SP_SETJMP), the
! label right after the call. mach/i51/be calls the register entry
! .R6___setjmp (mach/i51/README, section 4) with env in R6:R7, savemask
! in R4:R5 and the address in R2:R3, and drops nothing after it; the EM
! entry ___setjmp, for any other caller, loads them from the EM stack,
! where the caller pops them after the label. No frame is made, so LB is
! the caller's and .sp is the SP of the caller at the label. The buffer
! gets the resume address, the hardware SP of the caller (without
! setjmp's return address), SP and LB, then the 16 bytes of the variable
! pool (idata POOL..POOL+15, mach/i51/be): longjmp puts them back, so
! that the caller of setjmp saves only the pool slots it uses itself,
! and may keep variables there (mach/i51/be/ra.h, pool_plan). One loop
! copies SP, LB and the pool. i51 has no signal masks: savemask is
! ignored, as in setjmp.e without _POSIX_SOURCE and __BSD4_2.
!
! void longjmp(jmp_buf env, int val), .R4_longjmp with env in R6:R7 and
! val in R4:R5: puts val (1 if 0) in .fra, loads the hardware SP, SP, LB
! and the pool, and jumps to the resume address, where the caller reads
! .fra -- what "gto" does with an EM descriptor (.gto,
! mach/i51/libem/frame.s).

.spl = 0x08		! mach/i51/libem/i51.h; .spl .. .lbh in a row
.sph = 0x09
.lbl = 0x0a
.lbh = 0x0b
.fra = 0x0e
POOL = 0x40		! mach/i51/libem/i51.h
HSP = 0x81
DPL = 0x82
DPH = 0x83

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define ___setjmp, _longjmp, .R4___setjmp, .R6___setjmp, .R4_longjmp

! The EM entries load the register arguments (mach/i51/README, section 4)
! and fall into the register entries; led drops an EM entry no call names.
___setjmp:
	! env in R6:R7, savemask in R4:R5
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
	inc dptr
	movx a,@dptr
	mov r4,a
	inc dptr
	movx a,@dptr
	mov r5,a
	inc dptr
	movx a,@dptr		! the resume address in R2:R3
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a
.R4___setjmp:		! (not called: names the entries for led, which
			! drops an unused EM entry before a .R4_ one)
.R6___setjmp:
	mov DPL,r6
	mov DPH,r7
	mov a,r2		! the resume address
	movx @dptr,a
	inc dptr
	mov a,r3
	movx @dptr,a
	inc dptr
	mov a,HSP		! the hardware SP
	add a,#0xfe
	movx @dptr,a
	inc dptr
	mov r0,#.spl		! SP, LB, then the pool
1:
	mov a,@r0
	movx @dptr,a
	inc dptr
	inc r0
	cjne r0,#.lbh+1,2f
	mov r0,#POOL
2:
	cjne r0,#POOL+16,1b
	clr a
	mov .fra,a
	mov .fra+1,a
	ret

_longjmp:
	! env in R6:R7, val in R4:R5
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
	inc dptr
	movx a,@dptr
	mov r4,a
	inc dptr
	movx a,@dptr
	mov r5,a
.R4_longjmp:
	mov .fra,r4		! val, 1 if 0
	mov a,r5
	mov .fra+1,a
	orl a,r4
	jnz 1f
	inc .fra
1:
	mov DPL,r6
	mov DPH,r7
	movx a,@dptr		! the resume address
	mov r4,a
	inc dptr
	movx a,@dptr
	mov r5,a
	inc dptr
	movx a,@dptr		! the hardware SP
	mov HSP,a
	inc dptr
	mov r0,#.spl		! SP, LB, then the pool
1:
	movx a,@dptr
	mov @r0,a
	inc dptr
	inc r0
	cjne r0,#.lbh+1,2f
	mov r0,#POOL
2:
	cjne r0,#POOL+16,1b
	mov DPL,r4
	mov DPH,r5
	clr a
	jmp @a+dptr
