#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/* ATmega328P: 32 KiB flash, 2 KiB SRAM, UART0 as the only console. No OS,
 * no time, no signals, no files, no heap and no floating point. */

#define ACKCONF_WANT_EMULATED_TIME 0
#define ACKCONF_WANT_STANDARD_SIGNALS 0
#define ACKCONF_WANT_STANDARD_O 0
#define ACKCONF_WANT_MALLOC 0
#define ACKCONF_WANT_FLOAT 0

/* Unbuffered streams need neither malloc nor work at exit. */
#define ACKCONF_WANT_STDIO_BUFFERING 0
#define FOPEN_MAX 3

#endif
