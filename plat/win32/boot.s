#
! $Source$
! $State$
! $Revision$

! Startup code for the win32 platform: PE32 console executables for i386.

! Declare segments (the order is important).

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

begtext:
	! This code is placed at the image's entry point and is the first
	! thing that runs.  Unlike a Unix program, nothing useful has been
	! pushed on the stack: the loader just calls us.  The command line
	! comes from GetCommandLineA, which libsys' __sys_initmain splits
	! into argc and argv.  It returns a pointer to
	!
	!	{ int argc; char **argv; char **envp; }
	!
	! in a static area in .data.

	call __sys_initmain

	mov ecx, eax
	mov edx, (ecx)          ! argc
	mov ebx, 4(ecx)         ! argv
	mov eax, 8(ecx)         ! envp

	! Push the arguments in the order the EM startup expects: environ
	! first, then argv, then argc, then a dummy word that represents the
	! return argument of __m_a_i_n.

	push eax                ! environ
	push ebx                ! argv
	push edx                ! argc
	push 0                  ! dummy, representing the return argument
	xor ebp, ebp

	jmp __m_a_i_n

	! This provides an emergency exit routine used by EM.

.define EXIT
.extern EXIT
EXIT:
	push 1
	jmp __exit

	! The string heap grows through BRK (see mach/i386/libem/strhp.s).

.define BRK
.extern BRK
BRK:
	jmp _brk

! Define symbols at the beginning of our various segments, so that we can find
! them. (Except .text, which has already been done.)

.define begtext, begdata, begbss
.sect .data;       begdata:
.sect .rom;        begrom:
.sect .bss;        begbss:

! The EM trap numbers, which mach/i386/libem refers to by name.  They are
! defined here rather than in libsys because led only searches an archive
! once: a trap number that libem starts referring to while libsys.a is
! already past would stay undefined (that is what happened with ECASE before
! it moved here).  boot.o is linked unconditionally.

.define ERANGE, ESET, EIDIVZ, EHEAP, EILLINS, EODDZ, ECASE, EBADMON

ERANGE          = 1
ESET            = 2
EIDIVZ          = 6
EHEAP           = 17
EILLINS         = 18
EODDZ           = 19
ECASE           = 20
EBADMON         = 25

! Some magic data. All EM systems need these.

.define .trppc, .ignmask, _errno, .reghp, .limhp
.comm .trppc, 4
.comm .ignmask, 4
.comm _errno, 4
.comm .reghp, 4
.comm .limhp, 4
