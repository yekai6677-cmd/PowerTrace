ENTRY(reset)
MEMORY {
 FLASH (rx) : ORIGIN = 0x08000000, LENGTH = 32K
 RAM (rwx) : ORIGIN = 0x20000000, LENGTH = 8K
}
SECTIONS {
 .vectors : { KEEP(*(.vectors)) } >FLASH
 .text : { *(.text*) *(.rodata*) . = ALIGN(4); } >FLASH
 .ARM.exidx : { *(.ARM.exidx*) } >FLASH
 .data : { _data = .; *(.data*) . = ALIGN(4); _edata = .; } >RAM AT>FLASH
 _initial = LOADADDR(.data);
 .bss (NOLOAD) : { _bss = .; *(.bss*) *(COMMON) . = ALIGN(4); _end = .; } >RAM
 ASSERT(_end <= 0x20001900, "Less than 1792 bytes stack reserve")
}
