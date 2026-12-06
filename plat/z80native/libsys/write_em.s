#
! EM-level write entry.  The 1985 mach/z80 libem (trp.s, nop.s) calls
! "WRITE" with the three EM write arguments on the stack; the original z80
! libsys aliased WRITE to the C library's write.  Do the same here so the
! libem error and debug helpers link.

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define WRITE
WRITE:
	jp _write
