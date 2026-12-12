/*
 * ungetc.c - push a character back onto an input stream
 */
/* $Id$ */

#include <stdio.h>

#if ACKCONF_WANT_STDIO && ACKCONF_WANT_EMULATED_FILE

int ungetc(int ch, FILE* stream)
{
	unsigned char* p;
#ifdef ACKCONF_WANT_INLINE_STDIO_BYTE
	if (io_testflag(stream, _IONBF))
	{
		/* The byte belongs to the stream, even before the first read. */
		if (ch == EOF || !io_testflag(stream, _IOREAD) ||
		    io_testflag(stream, _IOWRITING) || stream->_count > 0)
			return EOF;
		stream->_char = (unsigned char)ch;
		stream->_ptr = stream->_buf = &stream->_char;
		stream->_bufsiz = 1;
		stream->_count = 1;
		stream->_flags = (stream->_flags & ~_IOEOF) | _IOREADING;
		return stream->_char;
	}
#endif

	if (ch == EOF || !io_testflag(stream, _IOREADING))
		return EOF;
	if (stream->_ptr == stream->_buf)
	{
		if (stream->_count != 0)
			return EOF;
		stream->_ptr++;
	}
	stream->_count++;
	p = --(stream->_ptr); /* ??? Bloody vax assembler !!! */
	/* ungetc() in sscanf() shouldn't write in rom */
	if (*p != (unsigned char)ch)
		*p = (unsigned char)ch;
#ifdef ACKCONF_STDIO_UNBUFFERED_DEFAULT
	stream->_flags &= ~_IOEOF;
	return (unsigned char)ch;
#else
	return ch;
#endif
}

#endif
