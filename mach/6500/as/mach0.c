/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#define RCSID0 "$Id$"

/*
 * Mostek 6500 options.
 */
#define	THREE_PASS	/* Distinguish short and long branches. */
#define	LISTING		/* Enable listing facilities. */
/* Relocatable output: the 6500 backend emits .l/.h byte operands as
 * separate relocations so a linked program can span modules.  (This
 * machine used to be built as a combined assembler/linker (ASLD), which
 * could not relocate the high byte of an undefined symbol at all.) */
#define	RELOCATION
/*
 * Every module starts on a 256-byte boundary in every section.  A .h
 * operand of a section-relative symbol is relocated against the section
 * with the high half of the offset (RELO1HI); that is only exact when the
 * section base and the module's origin in it are page aligned, so let
 * led pad each module to a page (it aligns os_size to os_lign).
 */
#undef	ALIGNSECT
#define	ALIGNSECT	256
