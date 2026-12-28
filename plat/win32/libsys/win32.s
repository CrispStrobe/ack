#
! $Source$
! $State$
! $Revision$

! Declare segments (the order is important).

.sect .text
.sect .rom
.sect .data
.sect .bss

! Access to kernel32, the only DLL this port links against.
!
! apelod turns every symbol named __imp_<name> in .text or .rdata into one
! slot of the PE import address table, so these slots must stay together and
! four bytes apart: they are one contiguous array of pointers and the loader
! fills them in with the real addresses of the functions when it loads the
! image.  Adding a kernel32 function means one slot here, one thunk below,
! and a prototype in win32.h.

.sect .rom
	.align 4
.define __imp_GetStdHandle, __imp_WriteFile, __imp_ReadFile
.define __imp_ExitProcess, __imp_VirtualAlloc, __imp_GetCommandLineA
.define __imp_GetFileType, __imp_SetFilePointer, __imp_CloseHandle
.define __imp_CreateFileA, __imp_GetCurrentProcessId
.define __imp_DeleteFileA, __imp_GetLastError
.define __imp_GetSystemTimeAsFileTime
__imp_GetStdHandle:
	.space 4
__imp_WriteFile:
	.space 4
__imp_ReadFile:
	.space 4
__imp_ExitProcess:
	.space 4
__imp_VirtualAlloc:
	.space 4
__imp_GetCommandLineA:
	.space 4
__imp_GetFileType:
	.space 4
__imp_SetFilePointer:
	.space 4
__imp_CloseHandle:
	.space 4
__imp_CreateFileA:
	.space 4
__imp_GetCurrentProcessId:
	.space 4
__imp_DeleteFileA:
	.space 4
__imp_GetLastError:
	.space 4
__imp_GetSystemTimeAsFileTime:
	.space 4
	.data4 0                      ! IAT terminator, before any other ROM data

.sect .text

! The thunks.
!
! The two conventions disagree about who cleans the stack.  ACK's C compiler
! pushes the arguments, calls, and then pops the arguments itself (like cdecl):
! the callee must leave them alone.  The Win32 stdcall functions pop their own
! arguments.  So a thunk cannot simply jump into the import slot -- then the
! arguments would be popped twice, and the C caller's "add esp, n" would eat
! n bytes of its own frame.
!
! Instead each thunk pushes a copy of the arguments, in reverse order, and
! calls the real function with those: the copy is what stdcall pops, and the
! caller's original arguments are still on the stack when we "ret" to it.
! Because each push moves the stack down by four and the next argument sits
! four bytes higher, the offset to read is the same for every push: the size
! of the argument list.

.define _k32_GetStdHandle
_k32_GetStdHandle:              ! (which)
	push 4(esp)
	call (__imp_GetStdHandle)
	ret

.define _k32_WriteFile
_k32_WriteFile:                 ! (handle, buffer, count, written, overlapped)
	push 20(esp)
	push 20(esp)
	push 20(esp)
	push 20(esp)
	push 20(esp)
	call (__imp_WriteFile)
	ret

.define _k32_ReadFile
_k32_ReadFile:                  ! (handle, buffer, count, read, overlapped)
	push 20(esp)
	push 20(esp)
	push 20(esp)
	push 20(esp)
	push 20(esp)
	call (__imp_ReadFile)
	ret

.define _k32_ExitProcess
_k32_ExitProcess:               ! (status); does not return
	push 4(esp)
	call (__imp_ExitProcess)
	ret

.define _k32_VirtualAlloc
_k32_VirtualAlloc:              ! (address, size, type, protect)
	push 16(esp)
	push 16(esp)
	push 16(esp)
	push 16(esp)
	call (__imp_VirtualAlloc)
	ret

.define _k32_GetCommandLineA
_k32_GetCommandLineA:           ! ()
	call (__imp_GetCommandLineA)
	ret

.define _k32_GetFileType
_k32_GetFileType:               ! (handle)
	push 4(esp)
	call (__imp_GetFileType)
	ret

.define _k32_SetFilePointer
_k32_SetFilePointer:            ! (handle, distance, distancehigh, method)
	push 16(esp)
	push 16(esp)
	push 16(esp)
	push 16(esp)
	call (__imp_SetFilePointer)
	ret

.define _k32_CloseHandle
_k32_CloseHandle:               ! (handle)
	push 4(esp)
	call (__imp_CloseHandle)
	ret

.define _k32_CreateFileA
_k32_CreateFileA:               ! (path, desired, share, security, disposition, attributes, template)
	push 28(esp)
	push 28(esp)
	push 28(esp)
	push 28(esp)
	push 28(esp)
	push 28(esp)
	push 28(esp)
	call (__imp_CreateFileA)
	ret

.define _k32_GetCurrentProcessId
_k32_GetCurrentProcessId:       ! ()
	call (__imp_GetCurrentProcessId)
	ret

.define _k32_DeleteFileA
_k32_DeleteFileA:               ! (path)
	push 4(esp)
	call (__imp_DeleteFileA)
	ret

.define _k32_GetLastError
_k32_GetLastError:              ! ()
	call (__imp_GetLastError)
	ret

.define _k32_GetSystemTimeAsFileTime
_k32_GetSystemTimeAsFileTime:    ! (filetime)
	push 4(esp)
	call (__imp_GetSystemTimeAsFileTime)
	ret
