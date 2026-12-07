/*
 * Platform configuration for plat/eater65c02 (MOS 6502/65C02).
 */

#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/* No floating point: mach/6500's libem only has the dum_float stub. */
#define ACKCONF_WANT_STDIO_FLOAT 0
#define ACKCONF_WANT_FLOAT 0

/* No clock, no processes, no popen on this board. */
#define ACKCONF_WANT_EMULATED_TIME 0
#define ACKCONF_WANT_EMULATED_POPEN 0

/* 16 KiB of RAM with the software stack near the top: keep stdio small.
 * A console wants unbuffered streams anyway: one write() per character,
 * no malloc for a buffer and no stdio work at exit. */
#define BUFSIZ 128
#define ACKCONF_WANT_STDIO_BUFFERING 0

/* Much smaller than the EM22 default; the 6502 has no room for the
 * Pascal file-buffer layout.  Keep PC_BUFLEN in sync in the descriptor
 * if the Pascal runtime is ever enabled here. */
#define PC_BUFLEN 64

#endif
