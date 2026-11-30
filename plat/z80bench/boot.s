#
! Startup for the Z80 bench: 32 KB ROM at 0x0000, 32 KB RAM at 0x8000,
! port 0 = output latch / input buffer. Code is 8080 (i80 backend).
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
	lxi sp, 0		! stack grows down from the top of RAM

	! Copy initialised data from ROM (endrom) to RAM (begdata..enddata).

	lxi h, endrom
	lxi d, begdata
	lxi b, enddata
1:
	mov a, d
	cmp b
	jnz 2f
	mov a, e
	cmp c
	jz 3f
2:
	mov a, m
	stax d
	inx h
	inx d
	jmp 1b
3:

	! Clear BSS (begbss..endbss).

	lxi h, begbss
	lxi b, endbss
1:
	mov a, h
	cmp b
	jnz 2f
	mov a, l
	cmp c
	jz 3f
2:
	mvi m, 0
	inx h
	jmp 1b
3:

	! main(1, { "z80bench", 0 }, { 0 })

	lxi h, argv0 + 2
	push h			! envp: points at the null terminator
	lxi h, argv0
	push h
	lxi h, 1
	push h
	call __m_a_i_n

.define EXIT, __exit
EXIT:
__exit:
	di
1:
	hlt
	jmp 1b

! Define symbols at the beginning of our various segments, so that we can find
! them. (Except .text, which has already been done.)

.define begtext, begdata, begbss
.sect .data;       begdata:
.sect .rom;        begrom:
.sect .bss;        begbss:

! Some magic data. All EM systems need these.

.define .ignmask, _errno
.comm .ignmask, 2
.comm _errno, 2

! These are used specifically by the i80 code generator.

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
progname: .asciz 'z80bench'
