/*
 * printf - write on the standard output stream
 */
/* $Id$ */

#include <stdio.h>
#include <stdarg.h>
#include "doprnt.h"

#if ACKCONF_WANT_STDIO

int printf(const char* format, ...)
{
	va_list ap;
	int retval;

	/* vfprintf(stdout, format, ap), without its call */
	_vfprintf_stream = stdout;
	_doprnt_put = _vfprintf_putc;
	va_start(ap, format);
	retval = _vfprintf(format, ap);
	va_end(ap);

	return retval;
}

#endif
