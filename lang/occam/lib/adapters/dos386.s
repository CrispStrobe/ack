#
! The register-only DOS IOCTLs are reflected by the DPMI host.
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.define _ocm_dos_getinfo, _ocm_dos_setinfo, _ocm_dos_ready
_ocm_dos_getinfo:
	mov ebx, 4(esp)
	mov eax, 0x4400
	int 0x21
	jc error
	movzx eax, dx
	ret

_ocm_dos_setinfo:
	mov ebx, 4(esp)
	mov edx, 8(esp)
	and edx, 0xff
	mov eax, 0x4401
	int 0x21
	jc error
	xor eax, eax
	ret

_ocm_dos_ready:
	mov ebx, 4(esp)
	mov eax, 0x4406
	int 0x21
	jc error
	movzxb eax, al
	ret

error:
	movzx eax, ax
	push eax
	call __sys_seterrno
	pop ecx
	ret
