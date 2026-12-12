ENTRY(_start)
PHDRS {
    low PT_LOAD FLAGS(4);
    text PT_LOAD FLAGS(5);
    data PT_LOAD FLAGS(6);
}
SECTIONS {
    .low  0x000200000 : { *(.low) } :low
    .text 0x100100000 : { *(.text) *(.rodata) } :text
    .data 0x100200000 : { *(.data) } :data
    .bss : { *(.bss) } :data
}
