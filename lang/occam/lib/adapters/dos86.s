#
! DOS handle IOCTLs. Microsoft MS-DOS Encyclopedia, INT 21h 4400/4401/4406.
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define _ocm_dos_getinfo, _ocm_dos_setinfo, _ocm_dos_ready
_ocm_dos_getinfo:
	mov bx, sp
	mov bx, 2(bx)
	mov ax, 0x4400
	int 0x21
	jc error
	mov ax, dx
	ret

_ocm_dos_setinfo:
	mov bx, sp
	mov dx, 4(bx)
	and dx, 0xff
	mov bx, 2(bx)
	mov ax, 0x4401
	int 0x21
	jc error
	xor ax, ax
	ret

_ocm_dos_ready:
	mov bx, sp
	mov bx, 2(bx)
	mov ax, 0x4406
	int 0x21
	jc error
	xorb ah, ah
	ret

error:
	push ax
	call __sys_seterrno
	pop cx
	ret
