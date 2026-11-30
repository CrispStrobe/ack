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
	mov HSP,#STACK0
	! Data, BSS and a minimal stack must fit below .stacktop; otherwise
	! report 0xED instead of running into a trap.
	lcall .uart
	mov dptr,#endbss
	mov a,DPL
	add a,#.minstack
	mov r6,a
	mov a,DPH
	addc a,#0
	mov r7,a
	mov dptr,#.stacktop
	clr c
	mov a,DPL
	subb a,r6
	mov a,DPH
	subb a,r7
	jnc 1f
	mov a,#0xed
	ljmp .exit
1:
	! Copy initialised data: code[endrom ...] -> xdata[begdata, enddata).
	mov dptr,#endrom
	mov .t0,DPL
	mov .t1,DPH
	mov dptr,#begdata
	mov .t2,DPL
	mov .t3,DPH
2:
	mov dptr,#enddata
	mov a,.t2
	cjne a,DPL,3f
	mov a,.t3
	cjne a,DPH,3f
	sjmp 4f
3:
	mov DPL,.t0
	mov DPH,.t1
	clr a
	movc a,@a+dptr
	inc dptr
	mov .t0,DPL
	mov .t1,DPH
	mov DPL,.t2
	mov DPH,.t3
	movx @dptr,a
	inc dptr
	mov .t2,DPL
	mov .t3,DPH
	sjmp 2b
4:
	! Clear BSS: xdata[begbss, endbss).
	mov dptr,#begbss
5:
	mov .t0,DPL
	mov .t1,DPH
	mov dptr,#endbss
	mov a,.t0
	cjne a,DPL,6f
	mov a,.t1
	cjne a,DPH,6f
	sjmp 7f
6:
	mov DPL,.t0
	mov DPH,.t1
	clr a
	movx @dptr,a
	inc dptr
	sjmp 5b
7:
	! EM state.
	mov dptr,#.stacktop
	mov .spl,DPL
	mov .sph,DPH
	mov .lbl,DPL
	mov .lbh,DPH
	mov dptr,#endbss
	mov .hpl,DPL
	mov .hph,DPH
	mov .ignl,#0
	mov .ignh,#0
	mov .trpl,#0
	mov .trph,#0
	! _m_a_i_n(argc = 0, argv, envp), with argv and envp empty.
	mov dptr,#.nullv
	lcall .pushd
	mov dptr,#.nullv
	lcall .pushd
	mov dptr,#0
	lcall .pushd
	lcall __m_a_i_n
	clr a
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
	mov a,r6
	cjne a,#ESTACK,1f
	sjmp 2f
1:
	cjne a,#EHEAP,3f
2:
	mov a,#0xed
	sjmp .exit
3:
	mov a,#0xee
	sjmp .exit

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
