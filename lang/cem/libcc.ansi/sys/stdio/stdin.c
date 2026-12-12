/*
 * stdin.c - the standard stream stdin, unbuffered (data.c)
 */

#include <stdio.h>

#if ACKCONF_WANT_STDIO && ACKCONF_WANT_EMULATED_FILE && (!ACKCONF_WANT_STDIO_BUFFERING || defined(ACKCONF_STDIO_UNBUFFERED_DEFAULT))

struct FILE __stdin = {
	0, 0, _IOREAD | _IONBF, 0,
	(unsigned char*)NULL, (unsigned char*)NULL,
};

#endif
