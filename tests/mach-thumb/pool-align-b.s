.sect .text
.define reset

exit_block:
    .data4 0x20026, 42

.thumb_func
reset:
    ldr r1, =exit_block
    movs r0, #0x20
    bkpt 0xab
1:  b 1b
.ltorg
