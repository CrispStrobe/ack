#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/* Preserve immediate I/O unless the program requests buffering. */
#define ACKCONF_STDIO_UNBUFFERED_DEFAULT 1
#define ACKCONF_WANT_STDIO_FLOAT 0
#define ACKCONF_WANT_INLINE_STDIO_BYTE 1
#define ACKCONF_HEAP_BRIDGE_PREFIX ack_darwin_
#define ACKCONF_WANT_EMULATED_TIME 0
#define ACKCONF_WANT_STANDARD_SIGNALS 0
#define ACKCONF_WANT_STANDARD_O 0

#endif
