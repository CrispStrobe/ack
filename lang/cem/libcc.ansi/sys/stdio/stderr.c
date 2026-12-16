/*
 * stderr.c - the standard stream stderr, unbuffered (data.c)
 */

#include <stdio.h>

#if ACKCONF_WANT_STDIO && ACKCONF_WANT_EMULATED_FILE && (!ACKCONF_WANT_STDIO_BUFFERING || defined(ACKCONF_STDIO_UNBUFFERED_DEFAULT))

struct FILE __stderr = {
	0, 2, _IOWRITE | _IONBF, 0,
	(unsigned char*)NULL, (unsigned char*)NULL,
};

#endif
