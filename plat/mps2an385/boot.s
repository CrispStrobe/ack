!
! Startup for the ARM MPS2 AN385 board (Cortex-M3, qemu -M mps2-an385).
!
! The image begins with the Cortex-M vector table, which qemu's -kernel
! loader reads: word 0 is the initial stack pointer, word 1 the reset vector
! with the Thumb state bit set.  `.thumb_func` gives the symbol the Thumb bit,
! so the vector table needs no hand-written +1.
!
! The interrupt vectors are all the same handler, which stops: the bring-up
! programs poll and only need the reset path.
!
! _main is called directly (not through __m_a_i_n): the platform passes no
! arguments, and a test program's return value becomes the exit status of
! qemu through the semihosting SYS_EXIT_EXTENDED call.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define _reset
! The C library's _exit is the assembly-level __exit (libsys/write.c).
.define __exit
.extern _main

.sect .text
	.data4 .stacktop		! 0: initial SP
	.data4 _reset			! 1: reset
	.data4 _fault			! 2: NMI
	.data4 _fault			! 3: hard fault
	.data4 _fault			! 4..10: reserved
	.data4 _fault
	.data4 _fault
	.data4 _fault
	.data4 _fault
	.data4 _fault
	.data4 _fault
	.data4 _fault			! 11: SVCall
	.data4 _fault			! 12: debug monitor
	.data4 _fault			! 13: reserved
	.data4 _fault			! 14: PendSV
	.data4 _fault			! 15: SysTick

.thumb_func
_reset:
	bl	_main
	! The C program's return value is the exit status: push it as _exit's
	! argument (the EM convention: the caller pushes, the callee never
	! returns).
	push	{r0}
	bl	__exit
1:	b	1b			! _exit does not return

.thumb_func
_fault:
	push	{r0, r1, r2}
	movs	r0, #0x20		! SYS_EXIT_EXTENDED: stop qemu
	ldr	r1, =blk01
	movs	r2, #3
	str	r2, [r1, #4]
	bkpt	0xab
2:	b	2b

blk01:
	.data4 0x20026			! ADP_Stopped_ApplicationExit
	.data4 3			! a fault: not a program exit status
	! The stack top is the top of the MPS2's 4 MB SSRAM.
	! (see plat/mps2an385/include/ack/plat.h)
	.ltorg

.define .stacktop
.stacktop = 0x00400000

! Symbols every EM system needs.

.define _errno, .trppc, .ignmask, _environ, _end
.comm _errno, 4
.comm .trppc, 4
.comm .ignmask, 4

.sect .data
begdata:
_environ:
	.data4 0
.sect .rom
begrom:
.sect .bss
begbss:
_end:
