@ The cartridge header, and what has to happen before C can run.
    .section .start, "ax"
    .arm
    .global _start
_start:
    b       boot
    .space  156                     @ The boot logo. Not ours to copy, and an emulator does without it.
    .ascii  "CARROTCOUNT\0"
    .ascii  "CCSE00"
    .byte   0x96, 0, 0
    .space  7
    .byte   0, 0                    @ version, and the checksum that build.py fills in
    .space  2
boot:
    ldr     sp, =0x03007F00
    ldr     r0, =__bss_start
    ldr     r1, =__bss_end
    mov     r2, #0
1:  cmp     r0, r1
    strlo   r2, [r0], #4
    blo     1b
    ldr     r0, =main
    mov     lr, pc
    bx      r0
2:  b       2b

    .section .rodata
    .global tiles, panel
    .balign 4
tiles:
    .incbin "tiles.bin"
    .balign 4
panel:
    .incbin "panel.bin"
    .balign 4
    .ascii  "CARROT LEVEL ROM"
    .global level
level:
    .incbin "level.bin"
