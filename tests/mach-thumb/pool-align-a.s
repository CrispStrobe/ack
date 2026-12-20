! No pool or alignment directive. The final halfword must not misalign B.
.sect .text
.extern reset
.data4 0x20004000
.data4 reset
mov r8, r8
