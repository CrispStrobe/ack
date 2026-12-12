/* Private ACK EM44W read adapter: packed fd, pointer, length at x28.
 * Darwin preserves x28 and returns the LP64 ssize_t in x0. */
.text
.globl _ack_darwin_read
.p2align 2
_ack_darwin_read:
    ldr w0, [x28]
    ldur x1, [x28, #4]
    ldur x2, [x28, #12]
    b _read
