#
! BIOS INT 16h/AH=1 tests ZF without removing the key; AH=0 consumes it.
! Return an unsigned character (including NUL), or OCM_NOT_READY (-2).
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
.define _ocm_pc86_poll
_ocm_pc86_poll:
	movb ah, 1
	int 0x16
	jz 1f
	xorb ah, ah
	int 0x16
	xorb ah, ah
	ret
1:
	mov ax, -2
	ret
