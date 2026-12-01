#
#include "i51.h"
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
! Startup, console and interrupt entry for the i51 platforms. The
! platform's boot.s provides the vector table and these symbols:
!   .stacktop  top of the main EM stack (xdata)
!   .isrtop    top of the interrupt EM stack, above .stacktop
!   .minstack  EM stack (bytes) a program must have left at reset
! The console is UART1, 9600 baud from 11.0592 MHz (timer 1, mode 2).

.define .start, .putc, .getc, .exit, .fatal, .isave, .irestore

TCON = 0x88
TMOD = 0x89
TH1 = 0x8d
SCON = 0x98
SBUF = 0x99
TR1 = 0x8e
RI = 0x98
TI = 0x99

.start:
	mov HSP,#endibss-1	! the hardware stack starts above the variables
	mov r0,#endibss-1	! clear 0x01 up to there: runtime state, leaf
	clr a			! block, pool, idata variables (.ibss);
1:				! .ign, .trp, HIN.. = 0
	mov @r0,a
	djnz r0,1b
	lcall .uart
	! Data, BSS and a minimal stack must fit below .stacktop; otherwise
	! report 0xED instead of running into a trap.
	mov dptr,#endbss
	mov .hpl,DPL		! the heap starts at endbss
	mov .hph,DPH
	mov a,DPL
	add a,#.minstack
	mov r6,a
	clr a
	addc a,DPH
	mov r7,a
	mov dptr,#.stacktop-4	! a bottom frame header: _m_a_i_n's frame
	mov .spl,DPL
	mov .sph,DPH
	mov .lbl,DPL
	mov .lbh,DPH
	clr c
	mov a,DPL
	subb a,r6
	mov a,DPH
	subb a,r7
	mov a,#0xed
	jc .exit
	! Copy initialised data: code[endrom ...] -> xdata[begdata, enddata);
	! then clear up to endbss (BSS follows the data).
	mov dptr,#enddata
	mov r4,DPL
	mov r5,DPH
	mov dptr,#endrom
	mov r2,DPL
	mov r3,DPH
	mov dptr,#begdata
2:
	mov a,DPL
	cjne a,0x04,3f		! R4
	mov a,DPH
	cjne a,0x05,3f		! R5
	sjmp 4f
3:
	push DPL
	push DPH
	mov DPL,r2
	mov DPH,r3
	clr a
	movc a,@a+dptr
	inc dptr
	mov r2,DPL
	mov r3,DPH
	pop DPH
	pop DPL
	movx @dptr,a
	inc dptr
	sjmp 2b
4:
	mov a,DPL
	cjne a,.hpl,5f
	mov a,DPH
	cjne a,.hph,5f
	sjmp 6f
5:
	clr a
	movx @dptr,a
	inc dptr
	sjmp 4b
6:
	! Initialised idata variables (.idata, mach/i51/be): their values
	! follow the data's in code memory, where R2:R3 now points.
	mov DPL,r2
	mov DPH,r3
	mov r0,#IDATA0
	sjmp 8f
7:
	clr a
	movc a,@a+dptr
	mov @r0,a
	inc dptr
	inc r0
8:
	cjne r0,#endidata,7b
	! _m_a_i_n(argc = 0, argv, envp), with argv and envp empty.
	mov dptr,#.nullv
	lcall .pushd
	lcall .push16		! R6:R7 still .nullv
	mov dptr,#0
	lcall .pushd
	lcall __m_a_i_n
	clr a
	ljmp .exit

! End of program: the status byte follows the output on the UART: the
! exit status; 0xEE after an unhandled trap and 0xED after a stack or
! heap overflow, both preceded by the trap number; 0xED alone if the
! program does not fit at reset. Then the CPU idles in SJMP $.
.exit:
	lcall .putc
1:
	jnb TI,1b
.halt:
	sjmp .halt
.fatal:
	mov a,r6
	lcall .putc
	mov a,r6		! ESTACK (16) and EHEAP (17): 0xED, else 0xEE
	anl a,#0xfe
	xrl a,#ESTACK
	add a,#0xff		! C: not one of them
	mov a,#0xed
	addc a,#0
	ljmp .exit

.putc:
	jnb TI,.putc
	clr TI
	mov SBUF,a
	ret
.getc:
	jnb RI,.getc
	clr RI
	mov a,SBUF
	ret

! Interrupt entry. The vector stub has pushed PSW, ACC, DPL and DPH and
! called us; we save the rest of the machine and runtime state exactly as
! it is -- possibly mid-update -- and switch to the interrupt EM stack.
! Handlers do not nest (all at the same priority).
.isave:
	pop DPH			! our return address
	pop DPL
	push BREG
	push 0x00
	push 0x01
	push 0x02
	push 0x03
	push 0x04
	push 0x05
	push 0x06
	push 0x07
	push .spl
	push .sph
	push .lbl
	push .lbh
	push .t0
	push .t1
	push .t2
	push .t3
	push .t4
	push .t5
	push .t6
	push .t7
	push .t8
	push .t9
	push .ta
	push .tb
	push .tc
	push .td
	push .te
	push .tf
	clr HIN			! the handler starts with nothing held
	clr HOUT
	clr HIN2
	push LEAF		! leaf locals: the handler may use them
	push LEAF+1
	push LEAF+2
	push LEAF+3
	push LEAF+4
	push LEAF+5
	push LEAF+6
	push LEAF+7
	push LEAF+8
	push LEAF+9
	push LEAF+10
	push LEAF+11
	push LEAF+12
	push LEAF+13
	push LEAF+14
	push LEAF+15
	push .fra
	push .fra+1
	push .fra+2
	push .fra+3
	push .fra+4
	push .fra+5
	push .fra+6
	push .fra+7
	mov r0,DPL
	mov r1,DPH
	mov dptr,#.isrtop
	mov .spl,DPL
	mov .sph,DPH
	mov .lbl,DPL
	mov .lbh,DPH
	mov DPL,r0
	mov DPH,r1
	clr a
	jmp @a+dptr

! Reached by LJMP from the stub after the handler returns.
.irestore:
	pop .fra+7
	pop .fra+6
	pop .fra+5
	pop .fra+4
	pop .fra+3
	pop .fra+2
	pop .fra+1
	pop .fra
	pop LEAF+15
	pop LEAF+14
	pop LEAF+13
	pop LEAF+12
	pop LEAF+11
	pop LEAF+10
	pop LEAF+9
	pop LEAF+8
	pop LEAF+7
	pop LEAF+6
	pop LEAF+5
	pop LEAF+4
	pop LEAF+3
	pop LEAF+2
	pop LEAF+1
	pop LEAF
	pop .tf
	pop .te
	pop .td
	pop .tc
	pop .tb
	pop .ta
	pop .t9
	pop .t8
	pop .t7
	pop .t6
	pop .t5
	pop .t4
	pop .t3
	pop .t2
	pop .t1
	pop .t0
	pop .lbh
	pop .lbl
	pop .sph
	pop .spl
	pop 0x07
	pop 0x06
	pop 0x05
	pop 0x04
	pop 0x03
	pop 0x02
	pop 0x01
	pop 0x00
	pop BREG
	pop DPH
	pop DPL
	pop ACC
	pop PSW
	reti
