/* Packed EM arguments -> Darwin registers. Keep return bits in x0 for ACK. */
.text
.p2align 2
.globl _ack_darwin_format_float
_ack_darwin_format_float:
    ldr d0, [x28]
    ldr w0, [x28, #8]
    ldur x1, [x28, #12]
    ldr w2, [x28, #20]
    ldr w3, [x28, #24]
    ldr w4, [x28, #28]
    b _ack_host_format_float

.globl _ack_darwin_strtod
_ack_darwin_strtod:
    stp x29, x30, [sp, #-16]!
    mov x29, sp
    ldr x0, [x28]
    ldr x1, [x28, #8]
    ldr x2, [x28, #16]
    bl _ack_host_strtod
    fmov x0, d0
    ldp x29, x30, [sp], #16
    ret
