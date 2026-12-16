/* Translate fixed-signature ACK LP64 heap calls to Darwin's register ABI. */
.text
.p2align 2
.globl _ack_darwin_malloc
_ack_darwin_malloc:
    ldr x0, [x28]
    b _malloc

.globl _ack_darwin_calloc
_ack_darwin_calloc:
    ldp x0, x1, [x28]
    b _calloc

.globl _ack_darwin_realloc
_ack_darwin_realloc:
    ldp x0, x1, [x28]
    b _realloc

.globl _ack_darwin_free
_ack_darwin_free:
    ldr x0, [x28]
    b _free