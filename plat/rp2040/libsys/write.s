!
! Console and exit for plat/rp2040: UART0 (PL011 at 0x40034000) on GP0.
!
! The RP2040 has no semihosting, so unlike plat/mps2-an385 this really drives
! the PL011.  _uartinit (called from boot.s) starts the crystal and runs
! CLK_PERI from it, releases the resets of the pins and UART0, routes GP0 to
! function 2 (UART0 TX) and programs 115200 8N1.
!
! EM calling convention: the caller pushes the arguments (so the last one is
! at sp+0), the callee leaves them and pushes its result on top of them.
!
! Exit convention (also in boot.s):
!   * the status is stored at 0x20041ffc and the line "exit <status>\n" is
!     written to UART0, then a single 0x04 (EOT) byte and a park loop;
!   * a runner stops on the EOT byte, reads the status word, and can also
!     compare the text with another emulator byte for byte.

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

! Initialise the console.  Clobbers r0-r3.
.define _uartinit
_uartinit:
	! The 12 MHz crystal.  After a boot from flash the chip runs from the
	! ring oscillator, whose frequency is not known well enough for a UART.
	! The start-up delay is 47 * 256 cycles, 1 ms.
	ldr	r3, =0x40024000		! XOSC
	movs	r1, #47
	str	r1, [r3, #0x0c]		! STARTUP
	ldr	r1, =0x00fabaa0		! ENABLE, 1..15 MHz
	str	r1, [r3, #0]		! CTRL
	ldr	r2, =0x40000		! (not for ever, if there is no crystal)
1:	ldr	r1, [r3, #4]		! STATUS: STABLE is bit 31
	cmp	r1, #0
	bmi	2f
	subs	r2, r2, #1
	bne	1b
2:
	! Release the resets of IO_BANK0 (bit 5), PADS_BANK0 (bit 8) and UART0
	! (bit 22), and wait until they are done.
	ldr	r3, =0x4000f000		! RESETS_RESET, clear alias
	ldr	r0, =0x00400120
	str	r0, [r3, #0]
	ldr	r3, =0x4000c000
	ldr	r2, =0x10000
1:	ldr	r1, [r3, #8]		! RESET_DONE
	ands	r1, r0
	cmp	r1, r0
	beq	2f
	subs	r2, r2, #1
	bne	1b
2:
	! CLK_PERI: source xosc (4 << 5), then ENABLE (bit 11).
	ldr	r3, =0x40008048		! CLOCKS_CLK_PERI_CTRL
	movs	r1, #0x80
	str	r1, [r3, #0]
	ldr	r1, =0x880
	str	r1, [r3, #0]
	! GP0 drives UART0 TX: IO_BANK0 GPIO0_CTRL.FUNCSEL = 2.
	ldr	r3, =0x40014000
	movs	r1, #2
	str	r1, [r3, #4]
	! PL011: 115200 8N1 from the 12 MHz clk_peri (IBRD 6, FBRD 33).
	ldr	r3, =0x40034000
	movs	r1, #0
	str	r1, [r3, #0x30]		! CR: off while configuring
	str	r1, [r3, #0x38]		! IMSC: no interrupts
	str	r1, [r3, #0x44]		! ICR: clear everything
	movs	r1, #6
	str	r1, [r3, #0x24]		! IBRD
	movs	r1, #33
	str	r1, [r3, #0x28]		! FBRD
	movs	r1, #0x70		! 8 bits, FIFOs on
	str	r1, [r3, #0x2c]		! LCR_H
	ldr	r1, =0x301		! UARTEN | TXE | RXE
	str	r1, [r3, #0x30]		! CR
	bx	lr

! Write the byte in r1; UART base in r2.  Clobbers r0.
_putc:
1:	ldr	r0, [r2, #0x18]		! FR
	lsls	r0, r0, #26		! TXFF is bit 5
	bmi	1b			! transmit FIFO full: wait
	str	r1, [r2, #0]
	bx	lr

! _write(fd, buffer, count) -> count written
!
! Arguments, as mach/thumb/mcg emits them: the first argument is on top
! ([sp]=fd, [sp+4]=buffer, [sp+8]=count), and the result comes back in r0 --
! the Thumb backend returns EM results in a register, so the callee pushes
! nothing (a pushed result would leak four bytes per call).
.define _write
_write:
	push	{lr}			! bl _putc clobbers lr
	ldr	r2, =0x40034000
	ldr	r3, [sp, #8]		! buffer
	ldr	r0, [sp, #12]		! count
	cmp	r0, #0
	beq	2f
1:	ldrb	r1, [r3]
	push	{r0}
	bl	_putc
	pop	{r0}
	adds	r3, r3, #1
	subs	r0, r0, #1
	bne	1b
2:	ldr	r0, [sp, #12]		! all bytes written, as the result
	pop	{r1}			! the return address
	bx	r1

! _read(fd, buffer, count) -> 0: no input device on the test platform
.define _read
_read:
	movs	r0, #0
	bx	lr

! .trp gets the EM trap number in r0. Bare firmware traps are fatal.
.define .trp
.trp:
	adds	r0, #128
	push	{r0}
	bl	__exit

! __exit(status): store the status, print "exit <status>\n" + EOT, park.
.define __exit
__exit:
	push	{lr}
	ldr	r0, [sp, #4]		! the status (sp moved by the push)
	ldr	r1, =0x20041ffc
	str	r0, [r1]

	push	{r0}
	ldr	r2, =0x40034000
	ldr	r3, =_s_exit
1:	ldrb	r1, [r3]
	cmp	r1, #0
	beq	2f
	bl	_putc
	adds	r3, r3, #1
	b	1b
2:	pop	{r0}
	bl	_putu

	ldr	r2, =0x40034000
	movs	r1, #10			! newline
	bl	_putc
	ldr	r2, =0x40034000
	movs	r1, #4			! EOT: the runner's stop byte
	bl	_putc
3:	b	3b

! Print r0 as an unsigned decimal number on the console.  Sets r2 to the
! UART base for _putc.  A 32-step shift/subtract divide by 10, because
! ARMv6-M has no divider.  Clobbers r0-r2 and the stack below sp.
_putu:
	push	{r4, r5, lr}
	mov	r4, r0
	sub	sp, #16
	mov	r5, sp
	adds	r5, #15
	movs	r0, #0
	strb	r0, [r5]		! NUL terminator
4:	movs	r0, #0			! quotient
	movs	r1, #0			! remainder
	movs	r2, #32
5:	lsls	r4, r4, #1		! carry = the dividend's top bit
	adcs	r1, r1			! r1 = 2*r1 + carry
	lsls	r0, r0, #1
	cmp	r1, #10
	blo	6f
	subs	r1, #10
	adds	r0, r0, #1
6:	subs	r2, r2, #1
	bne	5b
	adds	r1, #48			! '0'
	subs	r5, r5, #1
	strb	r1, [r5]
	mov	r4, r0
	cmp	r4, #0
	bne	4b
	ldr	r2, =0x40034000
7:	ldrb	r1, [r5]
	cmp	r1, #0
	beq	8f
	bl	_putc
	adds	r5, r5, #1
	b	7b
8:	add	sp, #16
	pop	{r4, r5, pc}

_s_exit:
	.ascii "exit "
	.data1 0

	.ltorg
