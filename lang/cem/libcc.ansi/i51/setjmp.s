#
! setjmp and longjmp for the i51 platforms (mach/i51), in place of
! core/setjmp/setjmp.e, which compiles to about 180 bytes there and
! copies the buffer with .blm.
!
! int __setjmp(jmp_buf env, int savemask): the front end passes the
! caller's resume address as a third argument (eval.c, SP_SETJMP). The
! arguments are on the EM stack (env at .sp, then savemask, then the
! address); no frame is made, so LB is the caller's and .sp is the SP of
! the caller with the arguments pushed, which its code after the call
! pops. The buffer gets the resume address, that SP, LB and the hardware
! SP of the caller (without setjmp's return address), then the 16 bytes
! of the variable pool (idata POOL..POOL+15, mach/i51/be): longjmp puts
! them back, so that the caller of setjmp saves only the pool slots it
! uses itself, and may keep variables there (mach/i51/be/ra.h,
! pool_plan). i51 has no signal
! masks: savemask is ignored, as in setjmp.e without _POSIX_SOURCE and
! __BSD4_2.
!
! void longjmp(jmp_buf env, int val): puts val (1 if 0) in .fra, loads
! SP, LB, the hardware SP and the pool, and jumps to the resume address, where the
! caller pops the arguments of its __setjmp and reads .fra -- what
! "gto" does with an EM descriptor (.gto, mach/i51/libem/frame.s).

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

.define ___setjmp, _longjmp

___setjmp:
	lcall 9f		! env in R2:R3
	inc dptr
	inc dptr
	movx a,@dptr		! the resume address
	mov r4,a
	inc dptr
	movx a,@dptr
	mov r5,a
	mov DPL,r2
	mov DPH,r3
	mov a,r4
	movx @dptr,a
	inc dptr
	mov a,r5
	movx @dptr,a
	inc dptr
	mov a,.spl		! SP, LB
	movx @dptr,a
	inc dptr
	mov a,.sph
	movx @dptr,a
	inc dptr
	mov a,.lbl
	movx @dptr,a
	inc dptr
	mov a,.lbh
	movx @dptr,a
	inc dptr
	mov a,HSP		! the hardware SP
	add a,#0xfe
	movx @dptr,a
	inc dptr
	mov r0,#POOL		! the pool, four bytes a turn
3:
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
	inc dptr
	inc r0
	cjne r0,#POOL+16,3b
	clr a
	mov .fra,a
	mov .fra+1,a
	ret

_longjmp:
	lcall 9f		! env in R2:R3
	movx a,@dptr		! val
	mov .fra,a
	inc dptr
	movx a,@dptr
	mov .fra+1,a
	orl a,.fra
	jnz 1f
	inc .fra
1:
	mov DPL,r2
	mov DPH,r3
	movx a,@dptr		! the resume address
	mov r4,a
	inc dptr
	movx a,@dptr
	mov r5,a
	inc dptr
	movx a,@dptr		! SP, LB
	mov .spl,a
	inc dptr
	movx a,@dptr
	mov .sph,a
	inc dptr
	movx a,@dptr
	mov .lbl,a
	inc dptr
	movx a,@dptr
	mov .lbh,a
	inc dptr
	movx a,@dptr		! the hardware SP
	mov HSP,a
	inc dptr
	mov r0,#POOL		! the pool, four bytes a turn
3:
	movx a,@dptr
	mov @r0,a
	inc dptr
	inc r0
	movx a,@dptr
	mov @r0,a
	inc dptr
	inc r0
	movx a,@dptr
	mov @r0,a
	inc dptr
	inc r0
	movx a,@dptr
	mov @r0,a
	inc dptr
	inc r0
	cjne r0,#POOL+16,3b
	mov DPL,r4
	mov DPH,r5
	clr a
	jmp @a+dptr

! The first argument in R2:R3; DPTR at the second.
9:
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	mov r2,a
	inc dptr
	movx a,@dptr
	mov r3,a
	inc dptr
	ret
