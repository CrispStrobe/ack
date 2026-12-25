#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/* micro:bit v1 (nRF51822) (Cortex-M0): a bare board with semihosting as its only channel to
 * the host.  No OS, no time, no signals. */

#define ACKCONF_WANT_EMULATED_TIME 0
#define ACKCONF_WANT_STANDARD_SIGNALS 0
#define ACKCONF_WANT_STANDARD_O 0

/* stdio on the console: every stream unbuffered, so a program that uses
 * printf links no malloc and does no work at exit; there are no files
 * to open, so FOPEN_MAX only sizes the stream table.  %e, %f and %g are in
 * libfp.a, which a program links only if it needs them.
 * (Same choices as plat/mps2an385.) */
#define ACKCONF_WANT_STDIO_BUFFERING 0
/* libfp.a has printf and scanf with these */
#ifndef ACKCONF_WANT_STDIO_FLOAT
#ifdef FLOAT_LIBRARY
#define ACKCONF_WANT_STDIO_FLOAT 1
#else
#define ACKCONF_WANT_STDIO_FLOAT 0
#endif
#endif
#ifndef ACKCONF_WANT_STDIO_LONG_LONG
#ifdef FLOAT_LIBRARY
#define ACKCONF_WANT_STDIO_LONG_LONG 1
#else
#define ACKCONF_WANT_STDIO_LONG_LONG 0
#endif
#endif
#define FOPEN_MAX 8

#endif
