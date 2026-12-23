! EM traps stop here with the trap number in r24:r25. The address differs
! from avr_terminal, so a trap is not mistaken for an exit status.
.sect .text; .sect .rom; .sect .data; .sect .bss
.define __trap

.sect .text
__trap:
	cli
1:
	rjmp 1b
