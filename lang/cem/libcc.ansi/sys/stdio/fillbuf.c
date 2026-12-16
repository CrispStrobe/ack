/*
 * fillbuf.c - fill a buffer
 */
/* $Id$ */

#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>

#if ACKCONF_WANT_STDIO && ACKCONF_WANT_EMULATED_FILE

#if !ACKCONF_WANT_STDIO_BUFFERING

/* One read() per character, into a byte per descriptor (which ungetc
 * can give back). No output is buffered, so none needs flushing first. */
int __fillbuf(FILE* stream)
{
#ifndef ACKCONF_WANT_INLINE_STDIO_BYTE
	static unsigned char bytes[FOPEN_MAX];
#endif
	unsigned char* ch;
	int fd = fileno(stream);
	int n;

	stream->_count = 0;
	if (fd < 0 || io_testflag(stream, _IOEOF))
		return EOF;
#ifdef ACKCONF_WANT_INLINE_STDIO_BYTE
	ch = &stream->_char;
#else
	if (fd >= FOPEN_MAX)
		return EOF;
	ch = &bytes[fd];
#endif
	if (!io_testflag(stream, _IOREAD) || io_testflag(stream, _IOWRITING))
	{
		stream->_flags |= _IOERR;
		return EOF;
	}
	stream->_flags |= _IOREADING;
	stream->_buf = stream->_ptr = ch;
	stream->_bufsiz = 1;
	/* A one-byte read returns only -1, 0 or 1, even with wide ssize_t. */
	n = read(fd, (char*)ch, 1);
	if (n == 1)
	{
		stream->_ptr++;
		return *ch;
	}
	if (n == 0)
		stream->_flags |= _IOEOF;
	else
		stream->_flags |= _IOERR;
	return EOF;
}

#else

int __fillbuf(FILE* stream)
{
#ifndef ACKCONF_WANT_INLINE_STDIO_BYTE
	static unsigned char ch[FOPEN_MAX];
#endif
	int i;

	stream->_count = 0;
	if (fileno(stream) < 0)
		return EOF;
	if (io_testflag(stream, _IOEOF))
		return EOF;
	if (!io_testflag(stream, _IOREAD))
	{
		stream->_flags |= _IOERR;
		return EOF;
	}
	if (io_testflag(stream, _IOWRITING))
	{
		stream->_flags |= _IOERR;
		return EOF;
	}

	if (!io_testflag(stream, _IOREADING))
		stream->_flags |= _IOREADING;

	if (!io_testflag(stream, _IONBF) && !stream->_buf)
	{
		stream->_buf = (unsigned char*)malloc(BUFSIZ);
		if (!stream->_buf)
		{
			stream->_flags |= _IONBF;
		}
		else
		{
			stream->_flags |= _IOMYBUF;
			stream->_bufsiz = BUFSIZ;
		}
	}

	/* flush line-buffered output when filling an input buffer */
	for (i = 0; i < FOPEN_MAX; i++)
	{
		if (__iotab[i] && io_testflag(__iotab[i], _IOLBF))
			if (io_testflag(__iotab[i], _IOWRITING))
				(void)fflush(__iotab[i]);
	}

	if (!stream->_buf)
	{
#ifdef ACKCONF_WANT_INLINE_STDIO_BYTE
		stream->_buf = &stream->_char;
#else
		stream->_buf = &ch[fileno(stream)];
#endif
		stream->_bufsiz = 1;
	}
	stream->_ptr = stream->_buf;
	stream->_count = read(stream->_fd, (char*)stream->_buf, stream->_bufsiz);

	if (stream->_count <= 0)
	{
		if (stream->_count == 0)
		{
			stream->_flags |= _IOEOF;
		}
		else
			stream->_flags |= _IOERR;

		stream->_count = 0;
		return EOF;
	}
	stream->_count--;

	return *stream->_ptr++;
}

#endif

#endif
