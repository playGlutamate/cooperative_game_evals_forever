ENTRY(_start)
MEMORY {
    rom (rx) : ORIGIN = 0x08000000, LENGTH = 1M
    ram (w)  : ORIGIN = 0x02000000, LENGTH = 256K
}
SECTIONS {
    .text : { *(.start) *(.text*) *(.rodata*) } > rom
    .bss (NOLOAD) : ALIGN(4) { __bss_start = .; *(.bss*) *(COMMON) . = ALIGN(4); __bss_end = .; } > ram
    /DISCARD/ : { *(.ARM.*) *(.comment) *(.note*) }
}
