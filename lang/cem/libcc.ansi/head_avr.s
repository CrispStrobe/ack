! C entry for the AVR platforms: exit(main(0, NULL, NULL)).
! The boot code calls __m_a_i_n with the stack, .data and .bss ready.
.sect .text; .sect .rom; .sect .data; .sect .bss
.define __m_a_i_n
.extern _main, _exit

.sect .text
__m_a_i_n:
	clr r1
	push r1			! envp
	push r1
	push r1			! argv
	push r1
	push r1			! argc
	push r1
	call _main
	push r25		! exit's argument, low byte at the lower address
	push r24
	call _exit
1:
	rjmp 1b
