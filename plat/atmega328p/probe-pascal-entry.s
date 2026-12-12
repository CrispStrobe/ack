.sect .text; .sect .rom; .sect .data; .sect .bss
.define main
.extern _m_a_i_n
.sect .text
main:
	jmp _m_a_i_n
