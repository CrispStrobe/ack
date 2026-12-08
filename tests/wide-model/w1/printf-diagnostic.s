/* Diagnostic replacement for _vfprintf, NOT a formatter or a W1 gate.
 * Inspect the forwarded arguments without reproducing ACK va_arg codegen. */
.macro address reg, symbol
    adrp \reg, \symbol
    add \reg, \reg, :lo12:\symbol
.endm
.text
.globl _vfprintf
.type _vfprintf, %function
_vfprintf:
    address x9, w1_printf_format
    cmp x0, x9
    mov w0, #71
    b.ne .Lreturn

    ldr w9, [x1]
    cmp w9, #137
    mov w0, #72
    b.ne .Lreturn
    ldur x9, [x1, #4]                // pointer at unaligned EM byte offset 12
    address x10, w1_printf_bytes
    cmp x9, x10
    mov w0, #73
    b.ne .Lreturn
    ldrb w9, [x9]
    cmp w9, #'w'
    b.ne .Lreturn
    ldr w9, [x1, #12]
    cmp w9, #42
    mov w0, #74
    b.ne .Lreturn

    address x9, _vfprintf_stream
    ldr x9, [x9]
    address x10, __stdout
    cmp x9, x10
    mov w0, #75
    b.ne .Lreturn
    ldr w9, [x9, #4]                // actual unbuffered stdout's fd
    cmp w9, #1
    b.ne .Lreturn
    address x9, _doprnt_put
    ldr x9, [x9]
    address x10, _vfprintf_putc
    cmp x9, x10
    mov w0, #76
    b.ne .Lreturn
    mov w0, #37                     // diagnostic sentinel, not byte count
.Lreturn:
    ret
.size _vfprintf, .-_vfprintf

.globl _vfprintf_putc
.type _vfprintf_putc, %function
_vfprintf_putc:
    brk #0                          // only a function-address placeholder
.size _vfprintf_putc, .-_vfprintf_putc

.bss
.balign 8
.globl _vfprintf_stream
_vfprintf_stream: .zero 8
.globl _doprnt_put
_doprnt_put: .zero 8
.section .note.GNU-stack,"",%progbits