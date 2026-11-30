#
! Startup for the STC12C5A60S2 (60 KB code, 1 KB of on-chip xdata). See mach/i51/README.
! The startup code itself is mach/i51/libem/start.s; this file gives
! the memory layout and the interrupt vector table.
!
! EM data is linked at xdata 0x0010; its initial contents follow the
! code (aslod -r). The main EM stack grows down from .stacktop; the
! top 96 bytes, up to .isrtop, are the interrupt handlers' EM stack.

PSW = 0xd0
ACC = 0xe0
DPL = 0x82
DPH = 0x83

.define .stacktop, .isrtop, .nullv
.isrtop = 0x0400
.stacktop = .isrtop - 96

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text
begtext:
	ljmp .start
! Vectors at 0x0003 + 8 * N, from the datasheet (mach/i51/parts).
	ljmp .isr0		! 0: isr_int0 at 0x0003
	.space 5
	ljmp .isr1		! 1: isr_timer0 at 0x000b
	.space 5
	ljmp .isr2		! 2: isr_int1 at 0x0013
	.space 5
	ljmp .isr3		! 3: isr_timer1 at 0x001b
	.space 5
	ljmp .isr4		! 4: isr_uart at 0x0023
	.space 5
	ljmp .isr5		! 5: isr_adc at 0x002b
	.space 5
	ljmp .isr6		! 6: isr_lvd at 0x0033
	.space 5
	ljmp .isr7		! 7: isr_pca at 0x003b
	.space 5
	ljmp .isr8		! 8: isr_uart2 at 0x0043
	.space 5
	ljmp .isr9		! 9: isr_spi at 0x004b

! Stubs: save what the handler's code can change, call the C function
! (mach/i51/libem supplies an empty one for any not defined), restore.
.isr0:
	push PSW
	push ACC
	push DPL
	push DPH
	lcall .isave
	lcall _isr_int0
	ljmp .irestore
.isr1:
	push PSW
	push ACC
	push DPL
	push DPH
	lcall .isave
	lcall _isr_timer0
	ljmp .irestore
.isr2:
	push PSW
	push ACC
	push DPL
	push DPH
	lcall .isave
	lcall _isr_int1
	ljmp .irestore
.isr3:
	push PSW
	push ACC
	push DPL
	push DPH
	lcall .isave
	lcall _isr_timer1
	ljmp .irestore
.isr4:
	push PSW
	push ACC
	push DPL
	push DPH
	lcall .isave
	lcall _isr_uart
	ljmp .irestore
.isr5:
	push PSW
	push ACC
	push DPL
	push DPH
	lcall .isave
	lcall _isr_adc
	ljmp .irestore
.isr6:
	push PSW
	push ACC
	push DPL
	push DPH
	lcall .isave
	lcall _isr_lvd
	ljmp .irestore
.isr7:
	push PSW
	push ACC
	push DPL
	push DPH
	lcall .isave
	lcall _isr_pca
	ljmp .irestore
.isr8:
	push PSW
	push ACC
	push DPL
	push DPH
	lcall .isave
	lcall _isr_uart2
	ljmp .irestore
.isr9:
	push PSW
	push ACC
	push DPL
	push DPH
	lcall .isave
	lcall _isr_spi
	ljmp .irestore

! Labels at the start of each data section.
.define begtext, begdata, begbss
.sect .data
begdata:
.sect .rom
begrom:
.sect .bss
begbss:
.nullv:			! empty argv and envp
	.space 2
