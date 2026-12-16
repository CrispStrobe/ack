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

! Enter the real file creation wrapper with a controlled, unrelated CX.
.define _dos_test_creat
_dos_test_creat:
	mov ecx, 12(esp)
	jmp __sys_rawcreat
