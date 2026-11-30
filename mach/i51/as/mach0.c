/*
 * 8051 (MCS-51) assembler: options. See mach/i51/README.
 *
 * Instruction operands of 16 bits (LJMP, LCALL, MOV DPTR,#) are
 * big-endian and are emitted byte by byte; data words (.data2) stay
 * little-endian, matching EM data on this target, so BYTES_REVERSED is
 * not defined.
 */
#define RCSID0 "$Id$"

#define LISTING
#define RELOCATION
#define THREE_PASS
