#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/* emvm: em22 code run by util/emvm, down to 8051s with 1 KB of RAM. */

#define ACKCONF_WANT_EMULATED_TIME 0
#define ACKCONF_WANT_STANDARD_SIGNALS 0
#define ACKCONF_WANT_STANDARD_O 0

/* No floating point in the interpreter: keep printf's float conversion
 * (about 1.4 KB of tables) out of every program. */
#define ACKCONF_WANT_STDIO_FLOAT 0

/* Pascal file buffers. The descr passes the same value to the Pascal
 * compiler as -B, so record and runtime agree. */
#define PC_BUFLEN 64

#define BUFSIZ 64

/* Runtime errors (Pascal, Modula-2, BASIC) by number: each language's
 * message table is about 1 KB. */
#define ACKCONF_WANT_RUNTIME_ERROR_TEXT 0

/* Modula-2 Streams buffers (three are static: input, output, error). */
#define ACKCONF_M2_BUFSIZ 64

/* Modula-2 InOut number buffer: WriteInt etc. use twice this in stack. */
#define ACKCONF_M2_NUMBUF 32

#endif
