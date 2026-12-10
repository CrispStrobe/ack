!
! Startup for the RP2040 (Raspberry Pi Pico), flash XIP at 0x10000000.
!
! The image is a real Pico image: boot2 (plat/rp2040/boot2.s, 256 bytes with
! the bootrom's CRC32) occupies flash+0x000, and this file's section starts at
! flash+0x100, so the Cortex-M0+ vector table below is exactly where the
! bootrom/boot2 hand-over expects it.  boot2 itself is a separate object
! because the mask ROM reads it as a 256-byte blob; the linker does not see
! it (see plat/rp2040/descr and NOTES-RP2040.md).
!
! Boot conventions:
!   * the stack grows down from 0x20040000, the top of the 256 KiB main
!     SRAM (the two 4 KiB scratch banks above it are left alone);
!   * .data's initial image is linked in RAM but stored behind the code in
!     flash at `endrom` (aout2uf2 -r / aout2hex -r), and copied here;
!   * .bss is cleared here;
!   * VTOR points at this table, so faults reach _fault instead of the
!     bootrom's table at 0;
!   * the console is UART0, a PL011 at 0x40034000 on GP0 (function 2), with
!     CLK_PERI on and the UART0 reset released;
!   * exit: `__exit(status)` (plat/rp2040/libsys) stores the status at
!     0x20041FFC and writes 0x04 (EOT) to the UART, then parks.  A runner
!     stops on the EOT byte and reads the status word; a fault stores
!     0xDEAD there instead.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define _reset
.define __exit
.define _write
.define _read
.define _fault
.extern _main
.extern _uartinit

.sect .text
_vectors:
	.data4 0x20040000		! 0: initial SP (top of main SRAM)
	.data4 _reset			! 1: reset (Thumb bit from .thumb_func)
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
	.data4 _fault			! 12: DebugMon
	.data4 _fault			! 13: reserved
	.data4 _fault			! 14: PendSV
	.data4 _fault			! 15: SysTick

.thumb_func
_reset:
	ldr	r0, =_vectors
	ldr	r0, [r0]
	mov	sp, r0			! the hardware does not reload SP on bx
	ldr	r0, =_vectors
	ldr	r1, =0xe000ed08		! SCB->VTOR
	str	r0, [r1]

	! Copy the initialised data from flash (endrom) to RAM.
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

4:	bl	_uartinit
	bl	_main
	push	{r0}			! __exit's argument
	bl	__exit
5:	b	5b

.thumb_func
_fault:
	ldr	r0, =0x20041ffc
	ldr	r1, =0xdead
	str	r1, [r0]
1:	b	1b

	.ltorg				! the literals of _reset and _fault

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
.sect .rom
begrom:
.sect .bss
begbss:
_end:
