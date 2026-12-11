/* ACK EM44W lseek bridge: int, signed 64-bit offset, int at 0/4/12. */
.text
.p2align 2
.globl _ack_darwin_lseek
_ack_darwin_lseek:
    ldr w0, [x28]
    ldur x1, [x28, #4]
    ldr w2, [x28, #12]
    b _lseek
