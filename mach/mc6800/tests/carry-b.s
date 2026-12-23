.sect .zero
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
.define target
.sect .text
! carry-a.s is linked first and has 5 bytes, so the module starts at 0x8005
! and target lands on 0x81FF.
.space 506
target:
	nop
	rts
