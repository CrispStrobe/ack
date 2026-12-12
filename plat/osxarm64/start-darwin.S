/* Darwin LC_MAIN bridge to the private EM44W C convention.
 * Darwin supplies argc/argv/envp in w0/x1/x2. ACK expects their packed
 * 4/8/8-byte packet at x28. Return the C status to the Darwin runtime. */
.text
.globl _main
.p2align 2
_main:
    stp x29, x30, [sp, #-32]!
    mov x29, sp
    str x28, [x29, #16]
    sub sp, sp, #32
    mov x28, sp
    str w0, [x28]
    stur x1, [x28, #4]
    stur x2, [x28, #12]
    adrp x9, _ack_environ@PAGE
    str x2, [x9, _ack_environ@PAGEOFF]
    bl _ack_main
#ifdef ACK_RUN_EXIT
    str w0, [x28]
    bl _exit
    brk #0
#endif
    mov sp, x29
    ldr x28, [x29, #16]
    ldp x29, x30, [sp], #32
    ret

/* libc's private environment cell; never binds to Darwin's environ. */
.globl _ack_environ
.private_extern _ack_environ
.zerofill __DATA,__bss,_ack_environ,8,3
