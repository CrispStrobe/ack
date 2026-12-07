! Section sizes over 64 KiB (M2), module B: this .text is more than 65536
! bytes long and _big sits past the 64 KiB boundary.  Module A calls it with
! a BL across modules, so both the assembler (ADDR_T in
! mach/thumb/as/mach0.c) and the linker see an address above 64 KiB.
!
! The word after _big holds _big's own address, odd because _big is a Thumb
! function: the test reads it out of the object to check the 32-bit address.

.sect .text
.sect .rom
.sect .data
.sect .bss

.define _big
.extern _done

.sect .text
	.space 65600		! push _big past the 64 KiB boundary

.thumb_func
_big:
	movs	r0, #42
	bx	lr
	.data4 _big		! _big's address as data (bit 0 set)
