/*
 * vfprintf - formatted output without ellipsis
 */
/* $Id$ */

#include <stdio.h>
#include <stdarg.h>
#include "doprnt.h"

#if ACKCONF_WANT_STDIO

int vfprintf(FILE* stream, const char* format, va_list arg)
{
	_vfprintf_stream = stream;
	_doprnt_put = _vfprintf_putc;
	return _vfprintf(format, arg);
}

#endif
