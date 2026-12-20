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

/* The PC-relative literal and ADR instructions round the PC down to a word
 * boundary. led rounds each input section's length to its own alignment, so
 * even an object with no literal pool must leave the next module word-aligned.
 */
#undef ALIGNSECT
#define ALIGNSECT 4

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
 * current section as a Thumb function.  Such a symbol's value in the object
 * file has bit 0 set -- the Thumb state bit of GNU's ELF convention -- so
 * that an address taken as data outside the defining module (a function
 * pointer, the vector table) can be used with bx/blx, which fault on an even
 * Thumb address.  Branches mask the bit off again (see the branch encoders in
 * mach5.c), and a reference resolved inside the same assembly keeps the even
 * address, exactly as GNU as does.
 *
 * MACH_LABEL_MARK records the marked label (newlabel, comm6.c) and
 * MACH_SYMBOL_VALUE sets the bit on the exported value (newident, comm6.c).
 */
#define MACH_LABEL_MARK(ip)	th_note_label(ip)
/*
 * A word that holds the address of a Thumb function defined in this
 * assembly -- a literal-pool word or a `.data4` -- carries the Thumb state
 * bit, the way GNU's linker applies the odd st_value.  The assembler resolves
 * such a reference itself (it never reaches the linker), so the bit has to be
 * added here.
 */
#define MACH_DATA_VALUE(e)	th_data_value(&(e))
#define MACH_SYMBOL_VALUE(ip, v)				\
	do {							\
		if (th_is_func(ip))				\
			(v) |= 1;				\
	} while (0)

extern void th_note_label(void* ip);
extern int th_is_func(void* ip);
extern void th_data_value(void* e); /* the expr_t of a data word */

