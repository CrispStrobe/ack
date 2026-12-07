!
! boot2: the RP2040 second-stage bootloader, in ACK Thumb assembly.
!
! WHY THIS EXISTS
!
! An RP2040 does not fetch code from flash at reset.  The mask ROM reads the
! first 256 bytes of the QSPI flash into SRAM at 0x20041F00, checks that the
! copy's header is sane and that the CRC32 in its last word covers the other
! 252 bytes, then jumps to word 1.  Those 256 bytes are boot2, and their job
! is to program XIP_SSI so that the flash becomes readable through the XIP
! window at 0x10000000; only then is the application's vector table at
! flash+0x100 reachable.
!
! This is NOT a copy of Raspberry Pi's bootrom (which is closed for this
! purpose) nor of the pico-sdk's boot2_w25q080.S: it is the W25Q080 /
! W25Q16JV sequence as documented in the RP2040 datasheet section 4.10 (XIP_SSI) and
! the W25Q16JV datasheet, written for ACK's assembler and sized to the same
! 256-byte budget.  The sequence it performs is the one the pico-sdk
! second-stage boot performs, in the same order:
!
!   1. QSPI pad setup (SCLK 8 mA, fast slew; Schmidt triggers off on SD0-3);
!   2. SSI off, 4-cycle baud, 1-cycle RX sample delay, 8-bit SPI frames;
!   3. read the flash status register 2 (0x35): if the quad-enable bit (0x02)
!      is clear, do a 01h write-enable + status write to set it, and poll
!      WIP (SR1 bit 0) until it clears;
!   4. a dummy 0xEB "fast read quad I/O" with the 0xA0 mode bits, so the
!      flash stops expecting an instruction prefix;
!   5. reconfigure SSI for continuous XIP reads (0xA0 mode bits, 8 address +
!      mode nibbles, 4 dummy cycles) and re-enable it;
!   6. branch to the vector table at 0x10000100, or return through lr when
!      the code was called from RAM (the pico-sdk runtime does that).
!
! Layout constraints:
!   * byte 0..3   initial stack pointer (the bootrom's SRAM copy stack)
!   * byte 4..7   reset vector: entry into the SRAM copy, Thumb bit set
!   * byte 252..255  CRC32 of bytes 0..251 (RP2040 bootrom algorithm)
!   * the whole thing is 256 bytes; the application starts at +0x100
! The CRC is written by plat/rp2040/tools/boot2crc.py, which the platform's
! build/test step runs after this file is assembled.
!
! Only r0-r3 and the stack are used, no absolute addresses below 0x20041F00,
! so the blob is position-independent: it runs identically from the SRAM copy
! (silicon) and from the flash window (rp2040js maps flash directly).

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

	.data4 0x20041f00		! 0: SP for the SRAM copy
	.data4 0x20041f01		! 4: reset: 0x20041f00, Thumb bit set

.thumb_func
_stage2:
	push	{lr}

	! 1. QSPI pads: SCLK drive strength 2 (8 mA) + slewfast; SD0-3 without
	!    input Schmidt trigger (datasheet section 2.19.6, pads_qspi).
	ldr	r3, =0x40040000		! PADS_QSPI_BASE
	movs	r0, #0x21		! (2 << DRIVE) | SLEWFAST
	str	r0, [r3, #4]		! GPIO_QSPI_SCLK
	ldr	r0, [r3, #8]		! GPIO_QSPI_SD0
	movs	r1, #2			! SCHMITT
	bics	r0, r1
	str	r0, [r3, #8]
	str	r0, [r3, #12]
	str	r0, [r3, #16]
	str	r0, [r3, #20]

	! 2. SSI: off, baud divider 4, 1-cycle sample delay, 8-bit frames.
	ldr	r3, =0x18000000		! XIP_SSI_BASE
	movs	r1, #0
	str	r1, [r3, #8]		! SSIENR = 0
	movs	r1, #4			! clk_sys / 4
	str	r1, [r3, #20]		! BAUDR
	movs	r1, #1
	movs	r2, #0xf0		! RX_SAMPLE_DLY: 8 bits of offset
	str	r1, [r3, r2]
	ldr	r1, =0x00070000		! DFS_32 = 7 (8 bits), TMOD = TX_AND_RX
	str	r1, [r3, #0]		! CTRLR0
	movs	r1, #1
	str	r1, [r3, #8]		! SSIENR = 1

	! 3. Is quad mode already enabled?  Status register 2, bit 1.
	movs	r0, #0x35		! READ_STATUS2
	bl	.read_sreg
	movs	r2, #2			! SREG_DATA: quad enable
	cmp	r0, r2
	beq	.skip_sreg

	movs	r2, #0x60		! DR0
	movs	r1, #6			! WRITE_ENABLE
	str	r1, [r3, r2]
	bl	.wait_ssi
	ldr	r1, [r3, r2]
	movs	r1, #1			! WRITE_STATUS (SR1)
	str	r1, [r3, r2]
	movs	r1, #0			! SR1 = 0 (clear block protection)
	str	r1, [r3, r2]
	movs	r1, #2			! SR2 = QE
	str	r1, [r3, r2]
	bl	.wait_ssi
	ldr	r1, [r3, r2]
	ldr	r1, [r3, r2]
	ldr	r1, [r3, r2]
1:	movs	r0, #5			! READ_STATUS1, poll WIP
	bl	.read_sreg
	movs	r1, #1
	tst	r0, r1
	bne	1b

.skip_sreg:
	! 4. Dummy 0xEB read with the mode-continuation bits.
	movs	r1, #0
	str	r1, [r3, #8]		! SSIENR = 0
	ldr	r1, =0x005f0300		! quad frames, 32 data bits, EEPROM_READ
	str	r1, [r3, #0]		! CTRLR0
	movs	r1, #0			! NDF = 0: one 32-bit read
	str	r1, [r3, #4]		! CTRLR1
	ldr	r1, =0x00002221		! addr_len 8, wait 4, inst 8b, 1C2A
	movs	r2, #0xf4		! SPI_CTRLR0
	str	r1, [r3, r2]
	movs	r1, #1
	str	r1, [r3, #8]		! SSIENR = 1
	movs	r2, #0x60		! DR0
	movs	r1, #0xeb		! READ_DATA_FAST_QUAD_IO
	str	r1, [r3, r2]
	movs	r1, #0xa0		! 24 address bits (0) + mode bits 1010
	str	r1, [r3, r2]
	bl	.wait_ssi

	! 5. Continuous XIP reads: no instruction, 0xA0 mode bits.
	movs	r1, #0
	str	r1, [r3, #8]
	ldr	r1, =0xa0002022		! XIP_CMD 0xA0, addr_len 8, wait 4, 2C2A
	movs	r2, #0xf4
	str	r1, [r3, r2]
	movs	r1, #1
	str	r1, [r3, #8]		! SSIENR = 1

	! 6. Back to the bootrom (lr != 0, RAM call) or into the image.
	pop	{r0}
	cmp	r0, #0
	beq	2f
	bx	r0
2:	ldr	r0, =0x10000100		! the vector table, 256 bytes into flash
	bx	r0

! Read a flash status register, given the command in r0; the value is
! returned in r0.  r3 must hold the SSI base.  Clobbers r0-r2.
.read_sreg:
	push	{lr}
	movs	r2, #0x60		! DR0
	str	r0, [r3, r2]
	bl	.wait_ssi
	ldr	r0, [r3, r2]		! the command's echo
	bl	.wait_ssi
	ldr	r0, [r3, r2]		! the status byte
	pop	{r1}
	bx	r1

! Wait until the SSI transmit FIFO is empty.
.wait_ssi:
	ldr	r1, [r3, #0x28]		! SR
	lsls	r1, r1, #29		! TFE is bit 2
	bpl	.wait_ssi
	bx	lr

! The literal pool, placed here so it is inside the 256-byte block.
	.ltorg

! The CRC32 placeholder; plat/rp2040/tools/boot2crc.py pads the blob to 252
! bytes and writes the checksum of bytes 0..251 over this word.
	.data4 0			! +252: CRC32
