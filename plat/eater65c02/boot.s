! Vectors and section-order anchors for plat/eater65c02.
!
! This object is linked first ({HEAD}), so its section declarations fix
! the final section numbering for the whole program; every module that
! mentions sections must use the same order (led merges by index):
!   0 .text  1 .rom  2 .data  3 .bss  4 .end  5 .zero  6 .vectors  7 .datacopy
!
! begdata and begbss live here because this is the first module in .data
! and .bss: the startup code copies the initialised-data image (stored at
! .datacopy) to begdata and clears memory from begbss up to endbss.

.define begdata, begbss, __start, __irq

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
.sect .zero
.sect .vectors
.sect .datacopy

.sect .data
begdata:

.sect .bss
begbss:

! 6502 vectors at $FFFA: NMI, RESET, IRQ/BRK.
.sect .vectors
	.data2	__irq
	.data2	__start
	.data2	__irq
