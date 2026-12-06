! Startup, zero-page runtime and console for plat/eater65c02.
!
! The zero-page pseudo registers the 6500 code generator and libem use
! (BASE = 240 means the second local base sits 240 bytes below the local
! base, so these all have to live in page zero).  The layout follows the
! old libmon head_em.s, minus the BBC Micro's OS workspace.
!
! The console is the board's own: VIA at $7FF0, PA1 driven as TX at
! 4800 8N1 (bw-board's GPASCAL preset decodes the bit-banged line).
! No debug port: the same ROM runs on the breadboard.

.define ADDR, ARTH, BASE, BRANCH, ERRPROC, EXG, HP, IGNMASK
.define LB, LBl, NBYTES, RETSIZE, RETURN, SIGN, SP, STACK
.define TRAPVAL, UNSIGN, Ytmp, hol0
.define Push, Pop, __start, __irq, __exit, _putc_raw, _sbrk
.define CVDST, CVSRC, CVAL, CFILL
.define EXIT, Mprint

VIA_ORB		= 0x7FF0	! output register B
VIA_ORA		= 0x7FF1	! output register A (TX on PA1)
VIA_DDRB	= 0x7FF2
VIA_DDRA	= 0x7FF3

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
.sect .zero
.sect .vectors
.sect .datacopy

! ---------------------------------------------------------------- page zero

.sect .zero

		! 76 bytes left free for a monitor, as head_em.s does
		.space 76

hol0:		.space 16	! line number / program name block
IGNMASK:	.space 2
ADDR:		.space 4	! indirect pointer and scratch
LB:		.space 2	! local base
LBl:		.space 2	! local base - BASE
SP:		.space 3	! software stack: [SP]=low, [SP+1]=high, SP+2=Y
HP:		.space 2	! heap pointer for sbrk
BRANCH:		.space 2
ERRPROC:	.space 2	! error handler address (0 = none)
Ytmp:		.space 1
EXG:		.space 2
ARTH:		.space 16	! arithmetic scratch
NBYTES:		.space 2
RETURN:		.space 4	! return value area
RETSIZE:	.space 1
SIGN:		.space 1
UNSIGN:		.space 1
TRAPVAL:	.space 1
STACK:		.space 1	! hardware stack pointer at entry
CPYSRC:		.space 2	! block copy source
CPYDST:		.space 2	! block copy destination
VIAOUT:		.space 1	! shadow of the VIA port A output
txbyte:		.space 1
txcnt:		.space 1
CVDST:		.space 2	! Cii/Cuu: destination size
CVSRC:		.space 2	! Cii/Cuu: source size
CVAL:		.space 4	! Cii/Cuu: bytes being converted
CFILL:		.space 1	! Cii/Cuu: 0x00 zero-extend, 0xFF sign-extend

! BASE is an absolute equate the code generator also emits; libem and
! this file need the same value, and it has to be visible at link time.
BASE = 240

! ---------------------------------------------------------------- console

.sect .text

! Transmit the byte in A over PA1 at 4800 8N1.  One bit is 208 cycles at
! 1 MHz; the board's decoder samples mid-bit, so txdelay is tuned to one
! bit period (see NOTES-6500.md).  Clobbers A, X, Y.
txchar:
	sta txbyte

	! start bit: PA1 low
	lda VIAOUT
	and #0xFD
	sta VIAOUT
	sta VIA_ORA
	jsr txdelay

	lda #8
	sta txcnt
1:	lsr txbyte
	lda VIAOUT
	and #0xFD
	bcc 2f
	ora #2
2:	sta VIAOUT
	sta VIA_ORA
	jsr txdelay
	dec txcnt
	bne 1b

	! stop bit: PA1 high
	lda VIAOUT
	ora #2
	sta VIAOUT
	sta VIA_ORA
	jsr txdelay
	rts

! One bit time at 1 MHz / 4800 baud = 208 cycles.  The caller's fixed
! instructions already take part of the period; this loop adds ~5N.
txdelay:
	ldy #32
1:	dey
	bne 1b
	rts

! void putc_raw(int c) -- one character to the console (C-callable).
! Returns 0: putc() checks the return value, so a stale RETURN word would
! make stdio believe the output failed.
_putc_raw:
	jsr Pro
	ldy #BASE+2
	lda (LBl),y
	jsr txchar
	lda #0
	sta RETURN
	sta RETURN+1
	ldy #0
	jmp Ret

! ---------------------------------------------------------------- monitor
! The Pascal runtime (lang/pc/libpc) and the old monitor interface call
! these two; they are the only pieces of mach/6500/libmon this platform
! needs, and head_em.s cannot be linked because it also owns the zero
! page and the startup.

! EXIT: the Pascal runtime's program exit.  Nothing to unwind on a ROM
! without a monitor, so it is the same end as __exit.
EXIT:
	jmp __exit

! Mprint: print the zero-terminated string whose address is in A(high)/
! X(low), as print.s does on the other 6500 machines.
Mprint:
	stx ADDR
	sta ADDR+1
	ldy #0
1:	lda (ADDR),y
	beq 2f
	jsr txchar
	iny
	bne 1b
2:	rts

! Push the register pair A(high)/X(low) on the EM stack.
Push:
	sty Ytmp
	ldy SP+2
	bne 1f
	dec SP+1
1:	dey
	dey
	sty SP+2
	pha
	txa
	sta (SP),y
	iny
	pla
	sta (SP),y
	ldy Ytmp
	rts

! Pop the register pair A(high)/X(low) from the EM stack.
Pop:
	sty Ytmp
	ldy SP+2
	lda (SP),y
	tax
	iny
	lda (SP),y
	iny
	bne 1f
	inc SP+1
1:	sty SP+2
	pha
	pla
	ldy Ytmp
	rts

! ---------------------------------------------------------------- syscalls

! void _exit(int status) -- send EOT so the runner can stop, then spin.
__exit:
	lda #4
	jsr txchar
1:	jmp 1b

! void* sbrk(int n) -- bump the heap pointer (starts at endbss).  Fails
! (returns -1) rather than running into the software stack at 0x3F00.
_sbrk:
	jsr Pro
	lda HP
	pha
	lda HP+1
	pha
	clc
	ldy #BASE+2
	lda HP
	adc (LBl),y
	tax
	iny
	lda HP+1
	adc (LBl),y
	cmp #0x3F
	bcs 1f
	sta HP+1
	stx HP
	pla
	sta RETURN+1
	pla
	sta RETURN
	ldy #2
	jmp Ret
1:	pla
	pla
	lda #0xFF
	sta RETURN
	sta RETURN+1
	ldy #2
	jmp Ret

! ---------------------------------------------------------------- startup

__start:
	sei
	cld
	ldx #0xFF
	txs			! hardware stack: page 1

	! VIA port A: PA1 output (TX), PA0 input (RX).  Set the output
	! level high *before* enabling the driver, or the DDR write looks
	! like a start bit to the board's serial decoder.
	lda #2
	sta VIAOUT
	sta VIA_ORA
	lda #2
	sta VIA_DDRA

	! Software stack: [SP]=0x3F00, Y=0xF0, so it starts at 0x3FF0 and
	! grows down towards the heap.
	lda #0xF0
	sta LB
	sta SP+2
	lda #0
	sta SP
	sta ERRPROC
	sta ERRPROC+1
	sta hol0
	sta hol0+1
	lda #0x3F
	sta SP+1
	sta LB+1

	! Heap starts at endbss and grows up towards the software stack.
	lda #[endbss].l
	sta HP
	lda #[endbss].h
	sta HP+1

	! Copy the initialised data image from ROM (.datacopy) to RAM.
	lda #[__data_copy].l
	sta CPYSRC
	lda #[__data_copy].h
	sta CPYSRC+1
	lda #[begdata].l
	sta CPYDST
	lda #[begdata].h
	sta CPYDST+1
1:	lda CPYDST
	cmp #[_edata].l
	bne 2f
	lda CPYDST+1
	cmp #[_edata].h
	beq 4f
2:	ldy #0
	lda (CPYSRC),y
	sta (CPYDST),y
	inc CPYSRC
	bne 3f
	inc CPYSRC+1
3:	inc CPYDST
	bne 1b
	inc CPYDST+1
	jmp 1b

	! Clear .bss (begbss .. endbss).
4:	lda #[begbss].l
	sta CPYDST
	lda #[begbss].h
	sta CPYDST+1
5:	lda CPYDST
	cmp #[endbss].l
	bne 6f
	lda CPYDST+1
	cmp #[endbss].h
	beq 8f
6:	ldy #0
	lda #0
	sta (CPYDST),y
	inc CPYDST
	bne 5b
	inc CPYDST+1
	jmp 5b

	! argc = 1, argv = { NULL }, envp = NULL, then the C entry.
8:	lda #0
	ldx #0
	jsr Push		! envp
	lda #[nullv].h
	ldx #[nullv].l
	jsr Push		! argv
	lda #0
	ldx #1
	jsr Push		! argc
	jsr __m_a_i_n
9:	jmp 9b			! __m_a_i_n calls exit, which never returns

! The IRQ/NMI handler: nothing on this machine needs interrupts yet.
__irq:
	rti

! ---------------------------------------------------------------- bss

.sect .bss
nullv:	.space 2		! empty argv vector

.sect .datacopy
__data_copy:
