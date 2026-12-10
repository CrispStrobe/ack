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
!              (aslod -m checks it at link time)
!   .uart      sets up the console, UART1 at 9600 baud from 11.0592 MHz
!   .putc      writes A to it
!   .exit      ends the program with status A

.define .start, .getc, .fatal, .isave, .irestore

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
	mov r0,#.tf		! .ign, .trp (0x16..0x19) and HIN, HOUT, HIN2
	clr a			! (.tf) = 0, with the scratch between; the
1:				! rest of idata is cleared where it holds
	mov @r0,a		! variables (below)
	dec r0
	cjne r0,#.ignl-1,1b
	lcall .uart
	! Data, BSS and a minimal stack fit below .stacktop: aslod -m checks
	! that when it links the program (the platform's descr).
	mov dptr,#endbss
	mov .hpl,DPL		! the heap starts at endbss
	mov .hph,DPH
	mov dptr,#.stacktop-4	! a bottom frame header: _m_a_i_n's frame
	mov .spl,DPL
	mov .sph,DPH
	mov .lbl,DPL
	mov .lbh,DPH
	! Copy initialised data: code[endrom ...] -> xdata[begdata, enddata);
	! then clear up to endbss (BSS follows the data).
	mov dptr,#enddata-DATA0	! the count (begdata = DATA0, i51.h)
	mov r4,DPL		! R5:R4 plus 1 each: DJNZ on both
	mov r5,DPH
	inc r4
	inc r5
	mov dptr,#endrom
#ifdef DUALDPTR
	! Two data pointers (AUXR1.DPS): the source in DPTR0, the
	! destination in DPTR1.
	inc AUXR1		! DPS is 0 at reset: INC and DEC toggle it
#else
	mov r2,DPL
	mov r3,DPH
#endif
	mov dptr,#begdata
	sjmp 2f
3:
#ifdef DUALDPTR
	dec AUXR1
	clr a
	movc a,@a+dptr
	inc dptr
	inc AUXR1
#else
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
#endif
	movx @dptr,a
	inc dptr
2:
	djnz r4,3b
	djnz r5,3b
	clr c			! the count of BSS bytes, endbss - DPTR, in
	mov a,.hpl		! R5:R4 plus 1 each again
	subb a,DPL
	mov r4,a
	mov a,.hph
	subb a,DPH
	mov r5,a
	inc r4
	inc r5
	clr a
	sjmp 4f
5:
	movx @dptr,a
	inc dptr
4:
	djnz r4,5b
	djnz r5,5b
	! Initialised idata variables (.idata, mach/i51/be): their values
	! follow the data's in code memory, where the source pointer now is.
#ifdef DUALDPTR
	dec AUXR1		! back to DPTR0
#else
	mov DPL,r2
	mov DPH,r3
#endif
	! (boot.s; IDATA0 or above the static frames), then clear the
	! uninitialised ones (.ibss) up to the hardware stack. Nothing else
	! in idata needs a value at reset (the trap state is in .ibss too).
	mov r0,#begidata
	sjmp 8f
7:
	clr a
	cjne r0,#endidata,1f	! C: an initialised one
1:
	jnc 6f
	movc a,@a+dptr
	inc dptr
6:
	mov @r0,a
	inc r0
8:
	cjne r0,#endibss,7b
	! _m_a_i_n(argc = 0, argv, envp), with argv and envp empty.
	mov dptr,#.nullv
	lcall .pushd
	lcall .push16		! R6:R7 still .nullv
	mov dptr,#0
	lcall .pushd
	lcall __m_a_i_n
	clr a
	ljmp .exit

! An unhandled trap: its number, then the status 0xED (ESTACK, EHEAP)
! or 0xEE, and the end (the platform's .exit).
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
#ifdef DUALDPTR
	xrl AUXR1,#1		! the other data pointer: a copy may be using it
	push DPL
	push DPH
	xrl AUXR1,#1
#endif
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
#ifdef DUALDPTR
	xrl AUXR1,#1
	pop DPH
	pop DPL
	xrl AUXR1,#1
#endif
	pop DPH
	pop DPL
	pop ACC
	pop PSW
	reti
