/* Fixed-signature EM44W termination; Darwin _exit does not run callbacks. */
.text
.p2align 2
.globl _ack_darwin_exit
_ack_darwin_exit:
    ldr w0, [x28]
    b __exit