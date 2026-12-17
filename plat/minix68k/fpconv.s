.define .cif8, .cuf8, .cfi, .fef8
.extern _soft_cif8, _soft_cuf8, _soft_cfi, _soft_fef8
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

.cif8:
    lea _soft_cif8,a0
    bra 1f
.cuf8:
    lea _soft_cuf8,a0
    bra 1f
.cfi:
    lea _soft_cfi,a0
1:
    pea 4(sp)
    jsr (a0)
    add.l #4,sp
    rts

.fef8:
    move.l 4(sp),a0
    pea 8(sp)
    move.l a0,-(sp)
    jsr _soft_fef8
    add.l #8,sp
    rts
