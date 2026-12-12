#
! $Source$
! $State$
! $Revision$

#include "libsysasm.h"

! Create or truncate a file.

.define __sys_rawcreat
__sys_rawcreat:
	! Copy filename to transfer buffer.

	mov eax, 4(esp)
	call .sys_scpyout
	jc 9f

	! INT 21h / AH=3Ch takes the file attributes in CX.
	! .sys_scpyout preserves the caller's ECX, which can hold anything.

	xchg edx, eax
	mov eax, 0x3c00
	mov ecx, 8(esp)
	call .sys_dpmidos

	jmp .sys_axret

9:
	jmp .sys_toolongret
