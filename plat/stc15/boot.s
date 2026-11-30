#
! Startup for the STC15F2K60S2 (mach/i51/README): 60 KB code, 1792 bytes of
! on-chip xdata at 0x0000. EM data is linked at 0x0010 in xdata; its
! initial contents follow the code (aslod -r) and are copied here.
! The console is UART1, 9600 baud from 11.0592 MHz (timer 1, mode 2).

! Runtime state: see mach/i51/libem/i51.h.
.spl = 0x08
.sph = 0x09
.lbl = 0x0a
.lbh = 0x0b
.hpl = 0x0c
.hph = 0x0d
.ignl = 0x16
.ignh = 0x17
.trpl = 0x18
.trph = 0x19
.t0 = 0x20
.t1 = 0x21
.t2 = 0x22
.t3 = 0x23
HSP = 0x81
DPL = 0x82
DPH = 0x83
TCON = 0x88
TMOD = 0x89
TH1 = 0x8d
SCON = 0x98
SBUF = 0x99
TR1 = 0x8e	! bits
RI = 0x98
TI = 0x99

XRAM_TOP = 0x0700	! 1792 bytes of xdata; the EM stack grows down from here

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text
begtext:
	ljmp start

start:
	mov HSP,#0x2f
	! Data, BSS and a minimal stack must fit below XRAM_TOP; otherwise
	! report 0xED (as util/emvm does) instead of running into a trap.
	mov dptr,#endbss + 128
	clr c
	mov a,#XRAM_TOP & 0xff
	subb a,DPL
	mov a,#XRAM_TOP >> 8
	subb a,DPH
	jnc 7f
	mov SCON,#0x50
	mov TMOD,#0x20
	mov TH1,#0xfd
	setb TR1
	setb TI
	mov a,#0xed
	ljmp .exit
7:
	! Copy initialised data: code[endrom ...] -> xdata[begdata, enddata).
	mov dptr,#endrom
	mov .t0,DPL
	mov .t1,DPH
	mov dptr,#begdata
	mov .t2,DPL
	mov .t3,DPH
1:
	mov dptr,#enddata
	mov a,.t2
	cjne a,DPL,2f
	mov a,.t3
	cjne a,DPH,2f
	sjmp 3f
2:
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
	sjmp 1b
3:
	! Clear BSS: xdata[begbss, endbss).
	mov dptr,#begbss
4:
	mov a,DPL
	mov .t0,a
	mov a,DPH
	mov .t1,a
	mov dptr,#endbss
	mov a,.t0
	cjne a,DPL,5f
	mov a,.t1
	cjne a,DPH,5f
	sjmp 6f
5:
	mov DPL,.t0
	mov DPH,.t1
	clr a
	movx @dptr,a
	inc dptr
	sjmp 4b
6:
	! EM state.
	mov .spl,#XRAM_TOP & 0xff
	mov .sph,#XRAM_TOP >> 8
	mov .lbl,.spl
	mov .lbh,.sph
	mov dptr,#endbss
	mov .hpl,DPL
	mov .hph,DPH
	mov .ignl,#0
	mov .ignh,#0
	mov .trpl,#0
	mov .trph,#0
	! UART1.
	mov SCON,#0x50
	mov TMOD,#0x20
	mov TH1,#0xfd
	setb TR1
	setb TI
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

! Console.
.define .putc, .getc, .exit, .fatal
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

! End of program: the status byte follows the output on the UART (0xEE
! after an unhandled trap, preceded by the trap number; 0xED, also
! preceded by it, when the trap is a stack or heap overflow; 0xED if the program's data does not fit),
! then the CPU idles.
.exit:
	lcall .putc
1:
	jnb TI,1b
.halt:
	sjmp .halt
.fatal:
	mov a,r6		! the trap number, then the status
	lcall .putc
	mov a,r6
	cjne a,#16,1f		! ESTACK or EHEAP: out of memory, as at reset
	sjmp 2f
1:
	cjne a,#17,3f
2:
	mov a,#0xed
	sjmp .exit
3:
	mov a,#0xee
	sjmp .exit

! Labels at the start of each data section.
.define begtext, begdata, begbss
.sect .data
begdata:
.sect .rom
begrom:
.sect .bss
begbss:
.nullv:
	.space 2
