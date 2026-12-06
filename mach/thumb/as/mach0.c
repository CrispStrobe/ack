/*
 * Thumb (ARMv6-M) assembler: options.
 *
 * Instructions are 16 bits (with a few 32-bit forms: BL, MRS, MSR and the
 * barriers), all little-endian, so BYTES_REVERSED/WORDS_REVERSED are not
 * defined; .data2/.data4 are little-endian like every other ACK target.
 *
 * THREE_PASS is needed for the literal pool: the offset of an `ldr rd, =x`
 * literal is only known once the pool (`.ltorg`) has been placed, so pass 2
 * records the pool addresses and pass 3 encodes them.
 */
#define RCSID0 "$Id$"

#define LISTING
#define RELOCATION
#define THREE_PASS

/*
 * Section addresses are 32 bits here, not the framework's `unsigned short`:
 * a Thumb program's .text is easily past 64 KiB (the test in
 * tests/mach-thumb/large.s links a .text over 64 KiB).  Everything that
 * indexes sections or emits an address in the framework goes through ADDR_T,
 * so the width is the only thing that has to change.
 */
#undef ADDR_T
#define ADDR_T unsigned int

/*
 * `.thumb_func` (GNU's spelling) marks the *next* label defined in the
 * current section as a Thumb function.  The value of such a symbol has bit 0
 * set -- the Thumb state bit of GNU's ELF symbol convention -- so that an
 * address taken as data (a function pointer, the vector table) can be used
 * with bx/blx, which fault on an even Thumb address.  Branches mask the bit
 * off again (see th_b/th_bcond/th_bl in mach5.c).
 *
 * The set of marked labels is kept in mach5.c, keyed by the symbol's
 * item_t, because a label's value is recomputed in every pass (newlabel in
 * comm6.c) and the expression type has no room for another flag.
 */
#define MACH_LABEL_VALUE(ip, v)					\
	do {							\
		if (th_mark_label(ip))				\
			(v) |= 1;				\
	} while (0)

extern int th_mark_label(void* ip);
