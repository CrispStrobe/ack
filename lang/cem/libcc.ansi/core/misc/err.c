/*
 * err.c - BSD-style error reporting
 */

#include <err.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void
verr(int eval, int use_errno, const char* fmt, va_list ap)
{
	if (fmt != NULL)
	{
		vfprintf(stderr, fmt, ap);
		if (use_errno)
			fprintf(stderr, ": %s", strerror(errno));
		fputc('\n', stderr);
	}
	else if (use_errno)
		fprintf(stderr, "%s\n", strerror(errno));

	if (eval != 0)
		exit(eval);
}

void
err(int eval, const char* fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	verr(eval, 1, fmt, ap);
	va_end(ap);
}

void
warn(const char* fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	verr(0, 1, fmt, ap);
	va_end(ap);
}

void
errx(int eval, const char* fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	verr(eval, 0, fmt, ap);
	va_end(ap);
}

void
warnx(const char* fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	verr(0, 0, fmt, ap);
	va_end(ap);
}
