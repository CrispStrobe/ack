! $Source$
! $State$
! $Revision$

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end ! only for declaration of _end, __end and endbss.
.sect .idata ! variables in idata (mach/i51/be): initialised,
.sect .ibss ! then cleared; the platform links them at IDATA0
.define	endtext, endrom, enddata, endbss, __end, endidata, endibss

	.sect .text
endtext:
	.sect .rom
endrom:
	.sect .data
enddata:
	.sect .end
__end:
endbss:
	.sect .idata
endidata:
	.sect .ibss
endibss:
