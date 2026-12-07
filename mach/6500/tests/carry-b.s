.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
.sect .zero
.sect .vectors
.sect .datacopy
.define target
.sect .text
! Follows a 255-byte hole, so target lands on 0x81FF (the module starts
! at 0x8100).  carry-a.s is linked first.
.space 255
target:
	nop
	rts
