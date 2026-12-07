!  $Id$ 
!
! Floating point and float conversion entry points for the ARM.
!
! mach/arm has no floating point library for 32-bit ARM: every routine the
! code generator can call is defined here, and each one traps with EILLINS
! (illegal instruction) instead of silently returning garbage.  C programs
! that do not use float or double never reach any of these.
!
! See NOTES-ARM.md: IEEE float support is future work (a soft-float runtime
! has to be written or ported).

.define .adf4, .adf8, .sbf4, .sbf8, .mlf4, .mlf8, .dvf4, .dvf8
.define .ngf4, .ngf8, .fif4, .fif8, .fef4, .fef8, .cmf4, .cmf8
.define .cff4, .cff8, .cfi, .cfu, .cif4, .cif8, .cuf4, .cuf8

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.adf4:
.adf8:
.sbf4:
.sbf8:
.mlf4:
.mlf8:
.dvf4:
.dvf8:
.ngf4:
.ngf8:
.fif4:
.fif8:
.fef4:
.fef8:
.cmf4:
.cmf8:
.cff4:
.cff8:
.cfi:
.cfu:
.cif4:
.cif8:
.cuf4:
.cuf8:
	MOV R0, #18		! EILLINS
	STMFD R12<, {R0}
	BAL _EmTrp
