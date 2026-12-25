#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/* RP2040 (Raspberry Pi Pico): a bare Cortex-M0+ with a PL011 UART as its
 * console.  No OS, no time, no signals. */

#define ACKCONF_WANT_EMULATED_TIME 0
#define ACKCONF_WANT_STANDARD_SIGNALS 0
#define ACKCONF_WANT_STANDARD_O 0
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
