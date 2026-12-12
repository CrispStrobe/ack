/* Linux write(int, const void *, size_t): preserve the full count/result. */
.text
.globl write
.type write, %function
write:
    uxtw x0, w0
    mov w8, #64
    svc #0
    ret
.size write, .-write
.section .note.GNU-stack,"",%progbits
