! C startup for the i51 platforms (mach/i51): _m_a_i_n, which .start
! (mach/i51/libem/start.s) calls with argc, argv and envp on the EM
! stack, and exit(). head_ac.e and sys/exit/exit.c do the same in EM;
! here main takes .start's arguments where they are instead of a copy,
! environ is left NULL (the environment is empty; getenv, setenv and
! putenv accept that), and exit needs no frame. A program links
! neither the atexit table nor stdio's cleanup unless it uses them:
! atexit() and stdio set the hooks below (sys/exit/atexits.h).

.lbl = 0x0a		! mach/i51/libem/i51.h
.lbh = 0x0b
.fra = 0x0e
.ignl = 0x16
.ignh = 0x17
DPL = 0x82
DPH = 0x83
HSP = 0x81

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define __m_a_i_n, _exit, ___exit_atexit, ___exit_stdio

__m_a_i_n:
	mov .ignl,#0x38		! sim 1336: EIOVFL EIUND ECONV EFOVFL EFUNFL
	mov .ignh,#0x05
	mov DPL,.lbl		! the frame .start made for us, as .pro would:
	mov DPH,.lbh		! a longjmp to a setjmp in main unwinds to it
	inc dptr		! and takes the hardware SP from it (BASIC's
	inc dptr		! ON ERROR)
	mov a,HSP
	movx @dptr,a
	lcall _main
	mov r6,.fra		! exit(main's result)
	mov r7,.fra+1
	lcall .push16

! exit(status), EM convention: status on the EM stack, where it stays for
! _exit. First the atexit functions, then stdio's cleanup (C11 7.22.4.4).
_exit:
	mov dptr,#___exit_atexit
	lcall 1f
	mov dptr,#___exit_stdio
	lcall 1f
	ljmp __exit
1:
	movx a,@dptr		! call the hook at DPTR unless it is 0
	mov r2,a
	inc dptr
	movx a,@dptr
	mov DPH,a
	mov DPL,r2
	orl a,r2
	jz 2f
	clr a
	jmp @a+dptr		! its RET returns to our caller
2:
	ret

.sect .bss
___exit_atexit:
	.space 2
___exit_stdio:
	.space 2
