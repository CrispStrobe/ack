/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */

#include <stdarg.h>
#include "frontend.h"

extern int err, lineno;
extern char *curr_file;

static void diagnostic(const char *kind, const char *fmt, va_list args)
{
	fprintf(stderr, "%s (%d) %s: ", curr_file, lineno, kind);
	vfprintf(stderr, fmt, args);
	fputc('\n', stderr);
}

void report(const char *fmt, ...)
{
	va_list args;
	va_start(args, fmt);
	diagnostic("F", fmt, args);
	va_end(args);
	err = 1;
}

void warning(const char *fmt, ...)
{
	va_list args;
	va_start(args, fmt);
	diagnostic("E", fmt, args);
	va_end(args);
}

void fatal(const char *fmt, ...)
{
	va_list args;
	va_start(args, fmt);
	diagnostic("X", fmt, args);
	va_end(args);
	exit(1);
}
