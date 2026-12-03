#
! Real-mode startup probe for the DOS386 execution harness.
! INT 2Fh/1687h returns AX=0 for an installed DPMI host; BX bit 0
! declares 32-bit client support. Preserve both words in DPMI.BIN and
! fail unless both properties hold. This is separate from the guest's
! own startup and cannot turn a failed guest into an execution pass.
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

start:
	mov ax, cs
	mov ds, ax
	mov ss, ax
	mov sp, stack_top
	mov ax, 0x1687
	int 0x2f
	mov cx, ax
	mov dx, bx
	mov ax, cs
	mov ds, ax
	mov (result), cx
	mov (result+2), dx
	mov dx, result_name
	xor cx, cx
	movb ah, 0x3c
	int 0x21
	jc failed
	mov bx, ax
	mov dx, result
	mov cx, 4
	movb ah, 0x40
	int 0x21
	jc failed
	cmp ax, 4
	jne failed
	movb ah, 0x3e
	int 0x21
	jc failed
	mov ax, (result)
	or ax, ax
	jne failed
	mov ax, (result+2)
	and ax, 1
	jz failed
	mov ax, 0x4c00
	int 0x21
failed:
	mov ax, 0x4c7e
	int 0x21

.sect .data
result_name: .ascii 'DPMI.BIN\0'
result: .data2 0, 0
.sect .bss
.space 256
stack_top:
