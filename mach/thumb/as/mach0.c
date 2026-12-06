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
