#
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
.define _dos_test_key
_dos_test_key:
	mov bx, sp
	mov cx, 2(bx)
	mov ax, 0x0500
	int 0x16
	xorb ah, ah
	ret
