#
! $Source$
! $State$
! $Revision$
!
! Linux/ARM EABI startup for the ACK (plat/linuxarm).
!
! Declare segments (the order is important).

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text

begtext:
	! This code is placed at the beginning of the ELF executable and is the
	! first thing that runs.
	!
	! On entry the Linux/ARM EABI stack looks like this:
	!
	! sp+..            NULL
	! sp+8+(4*argc)    env (X words)
	! sp+4+(4*argc)    NULL
	! sp+4             argv (argc words)
	! sp               argc
	!
	! The ACK expects __m_a_i_n to be entered with argc, argv and envp on
	! the EM stack, the first argument at the EM stack pointer:
	!
	! [R12]     argc
	! [R12+4]   env-less: argv
	! [R12+8]   envp
	!
	! The EM stack pointer is R12; R13 is the ACK's local base, so the
	! processor stack pointer is only used to read the kernel's arguments.

	MOV R12, R13		! EM stack pointer := kernel stack pointer
	LDR R0, [R13]		! R0 = argc
	ADD R1, R13, #4		! R1 = argv
	ADD R2, R1, R0, LSL #2	! R2 = argv + 4*argc = &argv[argc]
	ADD R2, R2, #4		! R2 = envp (skip the argv NULL terminator)

	STMFD R12<, {R0,R1,R2}

	BAL __m_a_i_n

! Define symbols at the beginning of our various segments, so that we can find
! them. (Except .text, which has already been done.)

.sect .data;       begdata:
.sect .rom;        begrom:
.sect .bss;        begbss:

! Some magic data. All EM systems need these.

.define .trppc, .ignmask, _errno
.comm .trppc, 4
.comm .ignmask, 4
.comm _errno, 4
