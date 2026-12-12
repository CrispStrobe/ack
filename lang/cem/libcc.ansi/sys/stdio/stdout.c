/*
 * stdout.c - the standard stream stdout, unbuffered (data.c)
 */

#include <stdio.h>

#if ACKCONF_WANT_STDIO && ACKCONF_WANT_EMULATED_FILE && (!ACKCONF_WANT_STDIO_BUFFERING || defined(ACKCONF_STDIO_UNBUFFERED_DEFAULT))

struct FILE __stdout = {
	0, 1, _IOWRITE | _IONBF, 0,
	(unsigned char*)NULL, (unsigned char*)NULL,
};

#endif
