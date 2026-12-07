/*
 * AVR (ATmega328P, avr5) assembler: options.
 *
 * Instructions are 16-bit words (jmp, call and 24-bit instructions take two
 * words), stored little-endian with the low byte first; 16- and 32-bit data
 * are little-endian too, so neither BYTES_REVERSED nor WORDS_REVERSED may be
 * defined here.  That is also what lets the existing host tools (asize, anm,
 * ashow, aelflod) read the objects, since they reject EM22 objects from the
 * big-endian em22 platform (NOTES-AVR.md, section 10).
 *
 * THREE_PASS: pass 1 sizes, pass 2 counts relocations and learns where
 * forward references land, pass 3 encodes.  A branch to a label further away
 * than the field reaches is refused rather than relaxed: AVR `rjmp` and the
 * conditional branches would need an unpredictable expansion, and the code
 * generator picks `jmp`/`call` where the distance is not bounded.
 *
 * LISTING is on because every other RELOCATION assembler has it and the
 * shared listing code in comm7.c is compiled against it.
 */
#define RCSID0 "$Id$"

#define LISTING
#define RELOCATION
#define THREE_PASS
