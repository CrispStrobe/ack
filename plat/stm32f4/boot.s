!
! Startup for the STM32F4 (Cortex-M4F, STM32F405/407-class).
!
! Flash is at 0x08000000 and main SRAM at 0x20000000 (stack top 0x20020000).
! The image begins with the Cortex-M vector table at the flash base, which is
! where qemu-system-arm -M netduinoplus2 (-kernel) loads it.  `.thumb_func`
! gives the reset and fault symbols their Thumb bit, so the vector table needs
! no hand-written +1.
!
! The section bases are what give the image its layout:
!   flash+0x000  vector table, .text and .rom, executed in place
!   flash+endrom .data's initial bytes, copied to SRAM by the startup
!   0x20000000   .data / .bss; the stack grows down from 0x20020000
!
! The console and exit use ARM semihosting, the same channel as mps2an385:
! SYS_WRITE0 writes one character and SYS_EXIT_EXTENDED returns the program's
! exit status to qemu.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define _reset
.define __exit
.extern _main

.sect .text
_vectors:
	.data4 0x20020000		! 0: initial SP (top of 128 KiB SRAM)
	.data4 _reset			! 1: reset
	.data4 _fault			! 2: NMI
	.data4 _fault			! 3: HardFault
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
	ldr	r0, =_vectors
	ldr	r0, [r0]
	mov	sp, r0			! the hardware does not reload SP on bx
	ldr	r0, =_vectors
	ldr	r1, =0xe000ed08	! SCB->VTOR
	str	r0, [r1]

	! Copy the initialised data from flash (endrom) to SRAM.
	ldr	r0, =endrom
	ldr	r1, =begdata
	ldr	r2, =enddata
1:	cmp	r1, r2
	beq	2f
	ldr	r3, [r0]
	str	r3, [r1]
	adds	r0, r0, #4
	adds	r1, r1, #4
	b	1b

	! Clear .bss.
2:	ldr	r1, =begbss
	ldr	r2, =endbss
3:	cmp	r1, r2
	beq	4f
	movs	r3, #0
	str	r3, [r1]
	adds	r1, r1, #4
	b	3b

4:	bl	_main
	push	{r0}			! __exit's argument
	bl	__exit
5:	b	5b

.thumb_func
_fault:
	push	{r0, r1, r2}
	movs	r0, #0x20		! SYS_EXIT_EXTENDED: stop qemu
	ldr	r1, =blk01
	movs	r2, #3
	str	r2, [r1, #4]
	bkpt	0xab
2:	b	2b

	.ltorg				! literals of _reset and _fault
.define .stacktop
.stacktop = 0x20020000

! Symbols every EM system needs, and the section markers the startup copies
! between (endrom/enddata/endbss come from mach/thumb/libend).
.define _errno, .trppc, .ignmask, _environ, _end
.comm _errno, 4
.comm .trppc, 4
.comm .ignmask, 4
.define .hol0
.comm .hol0, 8

.sect .data
begdata:
_environ:
	.data4 0
blk01:
	.data4 0x20026			! ADP_Stopped_ApplicationExit
	.data4 3			! a fault: not a program exit status
.sect .rom
begrom:
.sect .bss
begbss:
_end:
