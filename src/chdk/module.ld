/* Derived from pinned CHDK tools/link-boot.ld (GPL); include libm's function sections.
 * No exceptions are used by this C-only module. Unwind tables are discarded.
 */
ENTRY(_start)
SECTIONS
{
    .text : {
        link_text_start = .; _start = .;
        *(.entry) *(.text*) *(.glue_7t) *(.glue_7)
        . = ALIGN(4);
    }
    link_text_end = .;
    .data : {
        link_data_start = .;
        *(.rodata*) *(.rdata) *(.blob*)
        . = ALIGN(4); *(.data*) *(.sdata*) . = ALIGN(4);
    }
    link_data_end = .;
    .bss : {
        link_bss_start = .;
        *(.bss*) *(COMMON)
        . = ALIGN(16); _end = .;
    }
    link_bss_end = .;
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.eh_frame*) }
}
