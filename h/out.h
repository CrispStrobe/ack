/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */

#ifndef __OUT_H_INCLUDED
#define __OUT_H_INCLUDED

#include <stdint.h>

/*
 * output format for ACK assemblers
 */

struct outhead {
	uint16_t oh_magic;	/* magic number */
	uint16_t oh_stamp;	/* version stamp */
	uint16_t oh_flags;	/* several format flags */
	uint16_t oh_nsect;	/* number of outsect structures */
	uint16_t oh_nrelo;	/* number of outrelo structures */
	uint16_t oh_nname;	/* number of outname structures */
	uint32_t oh_nemit;		/* sum of all os_flen */
	uint32_t oh_nchar;		/* size of string area */
};

#define O_MAGIC	0x0202			/* magic number of output file */
#define	O_STAMP	0			/* version stamp */
#define O_STAMP_WIDE 1			/* 8-byte pointer slots (wide model);
					   see doc/WIDE-EM-SPEC.md */
#define MAXSECT	64			/* Maximum number of sections */

#define	HF_LINK	0x0004			/* unresolved references left */
#define	HF_8086	0x0008			/* os_base specially encoded */
#define	HF_WIDE	0x0010			/* pointer slots are 8 bytes wide */

struct outsect {
	uint32_t os_base;		/* startaddress in machine */
	uint32_t os_size;		/* section size in machine */
	uint32_t os_foff;		/* startaddress in file */
	uint32_t os_flen;		/* section size in file */
	uint32_t os_lign;		/* section alignment */
};

struct outrelo {
	uint16_t or_type;		/* type of reference */
	uint16_t or_sect;		/* referencing section */
	uint16_t or_nami;       /* referenced symbol index */
	uint32_t or_addr;		/* referencing address */
};

struct outname {
	union {
	  char	*on_ptr;		/* symbol name (in core) */
	  long	on_off;			/* symbol name (in file) */
	}	on_u;
#define on_mptr	on_u.on_ptr
#define on_foff	on_u.on_off
	uint16_t on_type;		/* symbol type */
	uint16_t on_desc;		/* debug info */
	uint32_t on_valu;		/* symbol value */
};

/*
 * relocation type bits
 */
#define RELSZ   0x0fff          /* relocation length */
#define RELO1        1          /* 1 byte */
#define RELO2        2          /* 2 bytes */
#define RELO4        3          /* 4 bytes */
#define RELOPPC      4          /* PowerPC 26-bit address */
#define RELOPPC_LIS  5          /* PowerPC lis */
#define RELOVC4      6          /* VideoCore IV address in 32-bit instruction */
#define RELOMIPS     7          /* MIPS */
#define RELO2HI      8          /* high 2 bytes of word */
#define RELO2HISAD   9          /* high 2 bytes of word, sign adjusted */
#define RELO8051A   10          /* 8051 AJMP/ACALL: address bits 10..8 in
                                   opcode bits 7..5, bits 7..0 in the next
                                   byte; same 2 KB page as the next
                                   instruction (led checks) */
#define RELOAVR13   11          /* AVR rjmp/rcall: 12-bit signed word offset
                                   from the end of the instruction */
#define RELOAVR7    12          /* AVR conditional branch: 7-bit signed word
                                   offset from the end of the instruction */
#define RELOAVRCALL 13          /* AVR jmp/call: 22-bit absolute word
                                   address in the second halfword */
#define RELOAVRLO8  14          /* lo8 of a byte address in an LDI */
#define RELOAVRHI8  15          /* hi8 of a byte address in an LDI */
#define RELOAVRLO8PM 16         /* lo8 of a code *word* address in an LDI */
#define RELOAVRHI8PM 17         /* hi8 of a code *word* address in an LDI */
#define RELOAVR8HI  18          /* hi8 of a byte address in one data byte */
#define RELOAVRPM   19          /* code word address in a data word */
#define RELOTHUMBBL 20          /* Thumb BL: a 24-bit signed offset split
                                   over the two halfwords of the 32-bit
                                   instruction (see mach/thumb/as) */
#define RELO1HC     21          /* high byte of a 16-bit address with an
                                   8-bit addend in the byte: led computes
                                   (symbol + byte) and writes the high byte,
                                   so the carry is exact for offsets 0..255 */
#define RELO1HI     22          /* high byte of a 16-bit address: the byte
                                   holds bits 15..8 of the addend (the low
                                   byte must be zero; led checks that the
                                   referenced section is 256-byte aligned) */
#define RELO8       24          /* 8 bytes, a whole pointer slot in a wide
                                   image; addend and result are 64-bit.
                                   20 is the Thumb BL relocation, 21 the ARM
                                   branch relocation. */
#define RELOARM     23          /* ARM mode B/BL: signed 24-bit word
                                   displacement in bits 23..0, the rest of
                                   the instruction word is kept */

#define RELPC	0x2000			/* pc relative */
#define RELBR	0x4000			/* High order byte lowest address. */
#define RELWR	0x8000			/* High order word lowest address. */

/*
 * section type bits and fields
 */
#define S_TYP	0x007F			/* undefined, absolute or relative */
#define S_EXT	0x0080			/* external flag */
#define S_ETC	0x7F00			/* for symbolic debug, bypassing 'as' */

/*
 * S_TYP field values
 */
#define S_UND	0x0000			/* undefined item */
#define S_ABS	0x0001			/* absolute item */
#define S_MIN	0x0002			/* first user section */
#define S_MAX	(S_TYP-1)		/* last user section */
#define S_CRS	S_TYP			/* on_valu is symbol index which contains value */

/*
 * S_ETC field values
 */
#define S_SCT	0x0100			/* section names */
#define S_LIN	0x0200			/* hll source line item */
#define S_FIL	0x0300			/* hll source file item */
#define S_MOD	0x0400			/* ass source file item */
#define S_COM	0x1000			/* Common name. */
#define S_STB	0xe000			/* entries with any of these bits set are
					   reserved for debuggers
					*/

/*
 * structure sizes on disk (bytes in file; add digits in SF_*)
 * Note! These are NOT the sizes in memory (64-bit architectures will have
 * a different layout).
 */
#define SZ_HEAD		20
#define SZ_SECT		20
#define SZ_RELO		10
#define SZ_NAME		12

/*
 * file access macros
 */
#define BADMAGIC(x)	((x).oh_magic!=O_MAGIC)
#define OFF_SECT(x)	SZ_HEAD
#define OFF_EMIT(x)	(OFF_SECT(x) + ((long)(x).oh_nsect * SZ_SECT))
#define OFF_RELO(x)	(OFF_EMIT(x) + (x).oh_nemit)
#define OFF_NAME(x)	(OFF_RELO(x) + ((long)(x).oh_nrelo * SZ_RELO))
#define OFF_CHAR(x)	(OFF_NAME(x) + ((long)(x).oh_nname * SZ_NAME))

#endif /* __OUT_H_INCLUDED */
