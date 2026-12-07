! End-of-section markers for mach/thumb platforms, linked last (libend.a).
!
! The startup of a bare-metal Thumb platform copies the initialised data
! between begdata/enddata, clears begbss/endbss, and knows where the ROM
! image of .data starts (endrom).  begdata and begbss are in the platform's
! boot.o (it is linked first, so they sit at the start of their sections);
! the `end` markers have to come from an object linked last.
!
! `.sect .end` is the framework's "no bytes" section: __end and endbss are
! defined at its base, which led places after .bss, so endbss is the first
! byte past the cleared area.

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
.define endtext, endrom, enddata, endbss, __end

	.sect .text
endtext:
	.sect .rom
endrom:
	.sect .data
enddata:
	.sect .end
__end:
endbss:
