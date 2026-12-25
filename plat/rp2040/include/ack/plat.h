#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/* RP2040 (Raspberry Pi Pico): a bare Cortex-M0+ with a PL011 UART as its
 * console.  No OS, no time, no signals. */

#define ACKCONF_WANT_EMULATED_TIME 0
#define ACKCONF_WANT_STANDARD_SIGNALS 0
#define ACKCONF_WANT_STANDARD_O 0
#define ACKCONF_WANT_STDIO_BUFFERING 0
#ifndef ACKCONF_WANT_STDIO_FLOAT	/* 1 for libfp.a */
#define ACKCONF_WANT_STDIO_FLOAT 0
#endif
#define FOPEN_MAX 8

#endif
