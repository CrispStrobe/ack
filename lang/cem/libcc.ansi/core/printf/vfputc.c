/*
 * vfputc - _vfprintf()'s output to a stream, for printf and vfprintf
 */

#include <stdio.h>
#include <stdarg.h>
#include "doprnt.h"

#if ACKCONF_WANT_STDIO

/* The stream _vfprintf() writes to through _vfprintf_putc. In a file of
 * its own, so that printf(), which sets both itself to save a call
 * level of stack, does not link vfprintf(). */
FILE* _vfprintf_stream;

int _vfprintf_putc(int c)
{
	putc(c, _vfprintf_stream);
	return ferror(_vfprintf_stream);
}

#endif
