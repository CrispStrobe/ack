/*
 * err.c - four-function subset of BSD-style error reporting
 *
 * ACK does not expose a portable program-name hook, so no name prefix is
 * printed. See tests/err/README.md for the supported interface.
 */

#include <err.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void
report(int use_errno, const char* fmt, va_list ap)
{
	int saved_errno = errno;

	if (fmt != NULL)
	{
		vfprintf(stderr, fmt, ap);
		if (use_errno)
			fputs(": ", stderr);
	}
	if (use_errno)
		fputs(strerror(saved_errno), stderr);
	fputc('\n', stderr);
}

void
err(int eval, const char* fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	report(1, fmt, ap);
	va_end(ap);
	exit(eval);
}

void
warn(const char* fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	report(1, fmt, ap);
	va_end(ap);
}

void
errx(int eval, const char* fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	report(0, fmt, ap);
	va_end(ap);
	exit(eval);
}

void
warnx(const char* fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	report(0, fmt, ap);
	va_end(ap);
}
