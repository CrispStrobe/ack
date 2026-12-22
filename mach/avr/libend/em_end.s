! End-of-section markers, linked last. begdata and begbss are in the
! platform's boot.o, which is linked first.
.sect .text; .sect .rom; .sect .data; .sect .bss
.define endtext, endrom, enddata, endbss, __end

.sect .text
endtext:
.sect .rom
endrom:
.sect .data
enddata:
.sect .bss
endbss:
__end:
