/* Private EM44W adapters for the ACK stream lifecycle. */
.text
.p2align 2
.globl _ack_darwin_open
_ack_darwin_open:
    ldr x0, [x28]
    ldr w1, [x28, #8]
    ldr w2, [x28, #12]
    b _ack_host_open

.globl _ack_darwin_close
_ack_darwin_close:
    ldr w0, [x28]
    b _close

.globl _ack_darwin_malloc
_ack_darwin_malloc:
    ldr x0, [x28]
    b _malloc

.globl _ack_darwin_free
_ack_darwin_free:
    ldr x0, [x28]
    b _free
