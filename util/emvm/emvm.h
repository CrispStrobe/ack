/* emvm: a small interpreter for em22 images (EM, 2-byte words and
 * pointers), written to run on the 8051 as well as on a host.
 *
 * The image (an em_ass e.out file) stays where the platform keeps it --
 * code memory on the 8051 -- and is read through em_image(). EM data,
 * heap and stack live in one byte array of EM_MEMSIZE bytes.
 *
 * The platform provides: */

#ifndef EMVM_H
#define EMVM_H

#include <stdint.h>

#ifndef EMCODE
#define EMCODE          /* SDCC: __code */
#endif
#ifndef EMXDATA
#define EMXDATA         /* SDCC: __xdata */
#endif
#ifndef EM_MEMSIZE
#define EM_MEMSIZE 0xF000u /* bytes of EM data + heap + stack */
#endif

/* Byte at offset i of the e.out image. */
extern uint8_t em_image(uint16_t i);

/* Console: fd 1 and 2 write here; fd 0 reads here. */
extern void em_putc(uint8_t c);
extern int em_getc(void); /* -1 at end of input */

/* Run the image. Returns the low byte of the program status, or 256 + trap
 * number for an unhandled trap, or one of the EMVM_E* codes below. */
extern int emvm_run(void);

#define EMVM_EBADIMAGE 512 /* not an em22 e.out image */
#define EMVM_ENOMEM 513    /* image data does not fit EM_MEMSIZE */
#define EMVM_ESTACK 514    /* stack ran into the heap */

/* After emvm_run() fails with a trap or EMVM_E*, the EM program counter
 * and opcode where it happened. */
extern uint16_t emvm_fault_pc;
extern uint8_t emvm_fault_op;

/* The last monitor call number that was not supported, or 0. */
extern uint16_t emvm_bad_mon;

#endif
