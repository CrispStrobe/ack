#!/bin/sh
# Default interrupt handler: the vector returns at once, and the C
# function does nothing. A program that defines the C function gets the
# vector's stub from mach/i51/be (.vec_<name>: save, call, restore), so
# the linker never pulls this member in for it, nor .isave/.irestore for
# a program without handlers.
cat <<END
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
.define .vec_$1, _$1
.vec_$1:
	reti
_$1:
	ret
END
