/* Private ACK EM44W entry: read the packed 4/8/8 packet from x28.
 * Tail-call fixed-signature Darwin write(int, const void *, size_t):
 * SP is still aligned and x30 points back into ACK C. Darwin preserves
 * x28 and returns the signed 64-bit ssize_t in x0, as ACK expects. */
.text
.globl _w5_darwin_write
.p2align 2
_w5_darwin_write:
    ldr w0, [x28]
    ldur x1, [x28, #4]
    ldur x2, [x28, #12]
#ifdef W5_SHORT_WRITE
    sub x2, x2, #1
#endif
    b _write
