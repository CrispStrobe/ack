.define _main
.extern .adf4
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

! Link-only fixture: single-precision addition needs the historical 68881 member.
_main:
	jmp .adf4
