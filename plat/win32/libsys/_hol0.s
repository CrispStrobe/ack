#
! $Source$
! $State$
! $Revision$

! Declare segments (the order is important).

.sect .text
.sect .rom
.sect .data
.sect .bss

! This data block is used to store information about the current line number
! and file.  The Pascal front end emits a reference to it for every statement,
! and libpascal's hol0.o writes it.

.define hol0
.define .hol0
.sect .bss
hol0:
.hol0:
    .space 8
