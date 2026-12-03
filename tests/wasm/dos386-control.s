#
! Independently specified protected-mode guest controls. ACK assembles and
! links the known i386 instructions with its DOS386 startup/runtime; no
! high-level frontend generates the tested status or payload. Use -.c for
! the C startup contract and literal expectations in dos-execution.py.
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
.define _main
.extern __sys_rawwrite, _close

_main:
	push payload_end-payload
	push payload
#ifdef GUEST_STDERR
	push 2
#else
	push 1
#endif
	call __sys_rawwrite
	add esp, 12
	cmp eax, payload_end-payload
	jne failed
#ifdef GUEST_TIMEOUT
	! Close the handle before looping so the parent can observe a durable
	! marker and distinguish guest execution from emulator startup timeout.
	push 1
	call _close
	add esp, 4
	or eax, eax
	jne failed
forever:
	jmp forever
#else
#ifdef GUEST_EXIT_ONE
	mov eax, 0x4c01
#else
	mov eax, 0x4c00
#endif
	int 0x21
#endif
failed:
	mov eax, 0x4c7f
	int 0x21

.sect .rom
payload:
#ifdef GUEST_TIMEOUT
	.ascii 'LOOP\r\n'
#else
#ifdef GUEST_STDERR
	.ascii 'ERR\r\n'
#else
#ifdef GUEST_WRONG_OUTPUT
	.ascii 'WRONG\r\n'
#else
#ifdef GUEST_MISSING_SPACE
	.ascii 'OK\r\n'
#else
	.ascii 'OK \r\n'
#endif
#endif
#endif
#endif
payload_end:
