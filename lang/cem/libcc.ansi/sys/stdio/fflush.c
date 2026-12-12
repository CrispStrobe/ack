/*
 * fflush.c - flush stream(s)
 */
/* $Id$ */

#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>
#include "../exit/atexits.h"

#if ACKCONF_WANT_STDIO && ACKCONF_WANT_EMULATED_FILE

#if ACKCONF_WANT_STDIO_BUFFERING

int fflush(FILE* stream)
{
	int count, c1, i, retval = 0;

	if (!stream)
	{
		for (i = 0; i < FOPEN_MAX; i++)
			if (__iotab[i] && io_testflag(__iotab[i], _IOWRITING) && fflush(__iotab[i]))
				retval = EOF;
		return retval;
	}

	if (io_testflag(stream, _IONBF))
	{
		stream->_count = 0;
		if (io_testflag(stream, _IOREAD) && io_testflag(stream, _IOWRITE))
			stream->_flags &= ~(_IOREADING | _IOWRITING);
		return 0;
	}
	if (!stream->_buf
	    || (!io_testflag(stream, _IOREADING)
	           && !io_testflag(stream, _IOWRITING)))
		return 0;
	if (io_testflag(stream, _IOREADING))
	{
		/* (void) fseek(stream, 0L, SEEK_CUR); */
		int adjust = 0;
		if (stream->_buf && !io_testflag(stream, _IONBF))
			adjust = stream->_count;
		stream->_count = 0;
		/* Give back the unread bytes in the buffer (as fseek does). */
		lseek(fileno(stream), -(off_t)adjust, SEEK_CUR);
		if (io_testflag(stream, _IOWRITE))
			stream->_flags &= ~(_IOREADING | _IOWRITING);
		stream->_ptr = stream->_buf;
		return 0;
	}

	if (io_testflag(stream, _IOREAD)) /* "a" or "+" mode */
		stream->_flags &= ~_IOWRITING;

	count = stream->_ptr - stream->_buf;
	stream->_ptr = stream->_buf;
	stream->_count = 0;

	if (count <= 0)
		return 0;

	if (io_testflag(stream, _IOAPPEND))
	{
		if (lseek(fileno(stream), 0L, SEEK_END) == -1)
		{
			stream->_flags |= _IOERR;
			return EOF;
		}
	}
	i = 0;
	while (i < count)
	{
		c1 = write(stream->_fd, (char*)stream->_buf + i, count - i);
		if (c1 <= 0)
		{
			stream->_flags |= _IOERR;
			return EOF;
		}
		i += c1;
	}
	return 0;
}

static void cleanup(void)
{
	int i;

	for (i = 0; i < FOPEN_MAX; i++)
		if (__iotab[i] && io_testflag(__iotab[i], _IOWRITING))
			(void)fflush(__iotab[i]);
}

/* exit() flushes the streams once a stream buffers output. */
void __register_stdio_cleanup(void)
{
	__exit_stdio = cleanup;
}

#else

/* No stream buffers output (ACKCONF_WANT_STDIO_BUFFERING): there is
 * nothing to write. On an input stream, drop a character given back
 * with ungetc, as fflush on an input stream does above. */
int fflush(FILE* stream)
{
	if (stream)
	{
		if (io_testflag(stream, _IOREADING))
			stream->_count = 0;
		/* There are no pending writes, but this is an output-to-input
		 * sequence point on an update stream. */
		if (io_testflag(stream, _IOREAD) && io_testflag(stream, _IOWRITE))
			stream->_flags &= ~(_IOREADING | _IOWRITING);
	}
	return 0;
}

#endif

#endif
