#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/* The 8080 code generator doesn't do floating point. */
#define ACKCONF_WANT_STDIO_FLOAT 0

/* No clock on the bench; time() is a stub returning 0. */
#define ACKCONF_WANT_EMULATED_TIME 0

#define ACKCONF_WANT_EMULATED_POPEN 0

/* 32 KB of RAM holds data, heap and stack. */
#define BUFSIZ 128

#endif
