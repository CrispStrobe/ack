#
! Small real-mode DOS test launcher. Unlike COMMAND.COM redirection syntax,
! INT 21h force-duplicate can capture stdout and stderr independently.
! Execute TEST.COM/EXE and write the actual 4Dh termination word to RESULT.BIN.
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

start:
	mov ax, cs
	mov ds, ax
	mov es, ax
	mov ss, ax
	mov sp, stack_top
	mov bx, 256
	movb ah, 0x4a
	int 0x21
	jc failed

	mov dx, stdout_name
	mov di, 1
	call redirect
	mov dx, stderr_name
	mov di, 2
	call redirect
	mov dx, stdin_name
	mov ax, 0x3d00
	int 0x21
	jc no_stdin
	mov bx, ax
	xor cx, cx
	movb ah, 0x46
	int 0x21
	jc failed
	movb ah, 0x3e
	int 0x21
no_stdin:
	mov ax, ds
	mov (parameters+4), ax
	mov (parameters+8), ax
	mov (parameters+12), ax
	mov (saved_sp), sp
	mov dx, program_name
	mov bx, parameters
	mov ax, 0x4b00
	int 0x21
	! DOS 2.x does not promise to preserve SS:SP around EXEC.
	mov bx, cs
	mov ds, bx
	mov ss, bx
	mov sp, (saved_sp)
	mov es, bx
	jc failed
	movb ah, 0x4d
	int 0x21
	mov (result), ax
	mov dx, result_name
	xor cx, cx
	movb ah, 0x3c
	int 0x21
	jc failed
	mov bx, ax
	mov dx, result
	mov cx, 2
	movb ah, 0x40
	int 0x21
	jc failed
	cmp ax, 2
	jne failed
	movb ah, 0x3e
	int 0x21
	mov ax, 0x4c00
	int 0x21

redirect:
	xor cx, cx
	movb ah, 0x3c
	int 0x21
	jc failed
	mov bx, ax
	mov cx, di
	movb ah, 0x46
	int 0x21
	jc failed
	movb ah, 0x3e
	int 0x21
	jc failed
	ret
failed:
	mov ax, 0x4c7d
	int 0x21

.sect .data
stdout_name: .ascii 'STDOUT.TXT\0'
stderr_name: .ascii 'STDERR.TXT\0'
stdin_name: .ascii 'STDIN.BIN\0'
result_name: .ascii 'RESULT.BIN\0'
#ifdef TARGET386
program_name: .ascii 'TEST.EXE\0'
#else
program_name: .ascii 'TEST.COM\0'
#endif
parameters: .data2 0, tail, 0, 0x5c, 0, 0x6c, 0
tail: .data1 0, 13
saved_sp: .data2 0
result: .data2 0
.sect .bss
.space 2048
stack_top:
