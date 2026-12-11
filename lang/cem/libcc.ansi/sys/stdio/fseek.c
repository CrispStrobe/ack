/*
 * fseek.c - perform an fseek
 */
/* $Id$ */

#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>
#include <limits.h>

#if ACKCONF_WANT_STDIO && ACKCONF_WANT_EMULATED_FILE

int fseek(FILE* stream, long int offset, int whence)
{
	int adjust = 0;
	long pos;

	if (io_testflag(stream, _IOREADING))
	{
		if (whence == SEEK_CUR && stream->_buf)
			adjust = stream->_count;
	}
	else if (io_testflag(stream, _IOWRITING))
	{
		if (fflush(stream) == EOF)
			return -1;
	}

	if (adjust > 0 && offset < LONG_MIN + (long)adjust)
		return -1;
	pos = lseek(fileno(stream), offset - adjust, whence);
	if (pos == -1)
		return -1;

	/* Only a successful seek clears EOF and discards pending input.
	 * Keep the error flag; rewind clears it explicitly. */
	stream->_flags &= ~_IOEOF;
	stream->_count = 0;
	if (io_testflag(stream, _IOREAD) && io_testflag(stream, _IOWRITE))
		stream->_flags &= ~(_IOREADING | _IOWRITING);

	stream->_ptr = stream->_buf;
	return 0;
}

#endif
