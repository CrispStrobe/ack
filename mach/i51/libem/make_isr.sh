#!/bin/sh
# Default interrupt handler: does nothing. A program that defines the
# C function of the same name replaces it (the linker only pulls this
# member in for an unresolved name).
cat <<END
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text
.define _$1
_$1:
	ret
END
