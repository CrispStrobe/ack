#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/* ARM MPS2 AN385 (Cortex-M3) under qemu: a bare board with semihosting as
 * its only channel to the host.  No OS, no time, no signals. */

#define ACKCONF_WANT_EMULATED_TIME 0
#define ACKCONF_WANT_STANDARD_SIGNALS 0
#define ACKCONF_WANT_STANDARD_O 0

#endif
