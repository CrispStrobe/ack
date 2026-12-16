.text
.globl _start
_start:
    mov x28, sp
    bl _w5_probe
    mov x8, #93
    svc #0

.section .low,"a",@progbits
    .word 91
