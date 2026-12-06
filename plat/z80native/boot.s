#
! Startup for the Z80 bench: 32 KB ROM at 0x0000, 32 KB RAM at 0x8000,
! port 0 = output latch / input buffer. Code is real Z80 (mach/z80 cg),
! so this platform needs its own copy of boot and libsys: the z80
! assembler accepts Z80 mnemonics, not the 8080 spellings of z80bench.
! The image is linked with DATA and BSS in RAM; aslod -r stores DATA's
! initial contents straight after ROM, at endrom, and we copy it here.

! Declare segments (the order is important).

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text
begtext:
	di
	ld sp, 0		! stack grows down from the top of RAM

	! Copy initialised data from ROM (endrom) to RAM (begdata..enddata).

	ld hl, endrom
	ld de, begdata
	ld bc, enddata
1:
	ld a, d
	cp b
	jp nz, 2f
	ld a, e
	cp c
	jp z, 3f
2:
	ld a, (hl)
	ld (de), a
	inc hl
	inc de
	jp 1b
3:

	! Clear BSS (begbss..endbss).

	ld hl, begbss
	ld bc, endbss
1:
	ld a, h
	cp b
	jp nz, 2f
	ld a, l
	cp c
	jp z, 3f
2:
	ld (hl), 0
	inc hl
	jp 1b
3:

	! main(1, { "z80native", 0 }, { 0 })

	ld hl, argv0 + 2
	push hl			! envp: points at the null terminator
	ld hl, argv0
	push hl
	ld hl, 1
	push hl
	call __m_a_i_n

.define EXIT, __exit
EXIT:
__exit:
	di
1:
	halt
	jp 1b

! Define symbols at the beginning of our various segments, so that we can find
! them. (Except .text, which has already been done.)

.define begtext, begdata, begbss
.sect .data;       begdata:
.sect .rom;        begrom:
.sect .bss;        begbss:

! Some magic data. All EM systems need these.

.define ignmask, _errno
.comm ignmask, 2
.comm _errno, 2

! Scratch words kept for compatibility with the runtime's expectations.

.define .retadr, .retadr1
.define .bcreg, .areg
.define .tmp1, .fra, block1, block2, block3

.comm .retadr, 2        ! used to save return address
.comm .retadr1, 2       ! reserve
.comm .bcreg, 2
.comm .areg, 2
.comm .tmp1, 2
.comm .fra, 8           ! 8 bytes function return area
block1: .space 4        ! used by 32 bits divide and
block2: .space 4        ! multiply routines
block3: .space 4        ! must be contiguous (.comm doesn't guarantee this)

.sect .data
argv0: .data2 progname, 0

.sect .rom
progname: .asciz 'z80native'
