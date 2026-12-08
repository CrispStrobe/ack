/* Linux syscall bridge for ACK's write(int, const void *, size_t). */
.text
.globl write
.type write, %function
write:
    uxtw x0, w0          // fd
    uxtw x2, w2          // EM44W size_t is an EM word for this staged build
    mov w8, #64
    svc #0
    ret                  // low word; ACK __flushbuf only tests equality to 1
.size write, .-write
.section .note.GNU-stack,"",%progbits