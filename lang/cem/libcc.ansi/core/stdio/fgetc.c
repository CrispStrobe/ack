/*
 * fgetc - get an unsigned character and return it as an int
 */
/* $Id$ */

#include <stdio.h>

#if ACKCONF_WANT_STDIO

int fgetc(FILE* stream)
{
#if ACKCONF_WANT_EMULATED_FILE && !ACKCONF_WANT_STDIO_BUFFERING
	/* getc() is fgetc() here: the test it would make */
	return --stream->_count >= 0 ? (int)*stream->_ptr++ : __fillbuf(stream);
#else
	return getc(stream);
#endif
}

#endif
