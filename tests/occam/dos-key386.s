#
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
.define _dos_test_key
_dos_test_key:
	mov ecx, 4(esp)
	mov eax, 0x0500
	int 0x16
	movzxb eax, al
	ret
