#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/* micro:bit v1 (nRF51822) (Cortex-M0): a bare board with semihosting as its only channel to
 * the host.  No OS, no time, no signals. */

#define ACKCONF_WANT_EMULATED_TIME 0
#define ACKCONF_WANT_STANDARD_SIGNALS 0
#define ACKCONF_WANT_STANDARD_O 0

/* stdio on the console: every stream unbuffered, so a program that uses
 * printf links no malloc and does no work at exit; there are no files
 * to open, so FOPEN_MAX only sizes the stream table.  No %e/%f/%g:
 * float conversion needs the soft-float runtime this target has not got.
 * (Same choices as plat/mps2an385.) */
#define ACKCONF_WANT_STDIO_BUFFERING 0
#define ACKCONF_WANT_STDIO_FLOAT 0
#define FOPEN_MAX 8

#endif
