/* AArch64 Linux syscall shim, deliberately not libc or an EM implementation. */
.text
.globl _start
.type _start, %function
_start:
    bl main
    mov w8, #93          // exit(main())
    svc #0
    brk #0
.size _start, .-_start

.globl w1_write
.type w1_write, %function
w1_write:
    uxtw x2, w1          // byte count (EM word)
    mov x1, x0           // buffer (EM pointer)
    mov w0, #1           // stdout
    mov w8, #64          // write
    svc #0
    ret                  // w0 is the C int result
.size w1_write, .-w1_write
.section .note.GNU-stack,"",%progbits
