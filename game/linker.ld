ENTRY(app_entry)
SECTIONS {
    . = 0x00500010;
    .text : { KEEP(*(.text.entry)) *(.text .text.*) }
    .rodata : { *(.rodata .rodata.*) }
    .data : { *(.data .data.*) }
    .bss (NOLOAD) : { *(.bss .bss.*) *(COMMON) }
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) *(.note*) }
    ASSERT(. <= 0x00507ea8, "Game exceeds original initialized program region")
}
