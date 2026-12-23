.sect .text; .sect .rom; .sect .data; .sect .bss
.define _main
.extern __m_a_i_n
.sect .text
_main:
	jmp __m_a_i_n
