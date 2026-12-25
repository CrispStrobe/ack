/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 *
 */

/**********************************************************************/
/*                                                                    */
/*               Several utility routines used throughout ack         */
/*               error handling, string handling and such.            */
/*                                                                    */
/**********************************************************************/

#include <errno.h>
#include <limits.h>
#include <stdlib.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
#include <ctype.h>
#include "ack.h"

#ifndef NORCSID
static char rcs_id[] = "$Id$";
#endif

extern char* progname;
extern int w_flag;
extern int n_error;

#ifdef DEBUG
#define OUTF stdout
#else
#define OUTF stderr
#endif

/* Read the decimal prefix as an int. Callers apply their own default
 * when the token is empty or starts with a name. */
int parse_int_prefix(const char* text, int* value)
{
	long parsed;

	errno = 0;
	parsed = strtol(text, NULL, 10);
	if (errno == ERANGE || parsed < INT_MIN || parsed > INT_MAX)
		return 0;
	*value = (int)parsed;
	return 1;
}

char* ack_basename(const char* string)
{
	static char retval[256];
	const char *last_dot, *last_start, *fetch;
	char* store;
	int ctoken;

	last_dot = (char*)0;
	last_start = string;
	for (fetch = string;; fetch++)
	{
		switch (ctoken = *fetch & 0377)
		{
			case SUFCHAR:
				last_dot = fetch;
				break;
			case '/':
				last_start = fetch + 1;
				break;
			case 0:
				goto out;
		}
	}
out:
	if (!*last_start)
		fuerror("empty filename \"%s\"", string);
	for (fetch = last_start, store = retval;
	     *fetch && fetch != last_dot && store < &retval[sizeof retval - 1]; fetch++, store++)
	{
		*store = *fetch;
	}
	*store = 0;
	return retval;
}

char* skipblank(char* str)
{
	char* ptr;

	for (ptr = str; *ptr == SPACE || *ptr == TAB; ptr++)
		;
	return ptr;
}

char* firstblank(char* str)
{
	char* ptr;

	for (ptr = str; *ptr && *ptr != SPACE && *ptr != TAB; ptr++)
		;
	return ptr;
}

/* VARARGS1 */
NORETURN void fatal(const char* fmt, ...)
{
	/* Fatal internal error */
	va_list ap;
	va_start(ap, fmt);
	fprintf(OUTF, "%s: fatal internal error, ", progname);
	vfprintf(OUTF, fmt, ap);
	fprintf(OUTF, "\n");
	quit(-2);
}

/* VARARGS1 */
void vprint(const char* fmt, ...)
{
	/* Diagnostic print, no auto NL */
	va_list ap;
	va_start(ap, fmt);
	vfprintf(OUTF, fmt, ap);
	va_end(ap);
}

/* VARARGS1 */
NORETURN void fuerror(const char* fmt, ...)
{
	/* Fatal user error */
	va_list ap;
	va_start(ap, fmt);
	fprintf(OUTF, "%s: ", progname);
	vfprintf(OUTF, fmt, ap);
	fprintf(OUTF, "\n");
	quit(-1);
}

/* VARARGS1 */
void werror(const char* fmt, ...)
{
	/* Warning user error, w_flag */
	va_list ap;
	if (w_flag)
		return;
	va_start(ap, fmt);
	fprintf(OUTF, "%s: warning, ", progname);
	vfprintf(OUTF, fmt, ap);
	fprintf(OUTF, "\n");
	va_end(ap);
}

/* VARARGS1 */
void error(const char* fmt, ...)
{
	/* User error, it is the callers responsibility to quit */
	va_list ap;
	va_start(ap, fmt);
	fprintf(OUTF, "%s: ", progname);
	vfprintf(OUTF, fmt, ap);
	fprintf(OUTF, "\n");
	n_error++;
	va_end(ap);
}

NORETURN void quit(int code)
{
	rmtemps();
	exit(code);
}

/******
    char *keeps(string)
        Keep the string in stable storage.
    throws(string)
        Remove the string stored by keep from stable storage.
        throws() is now a macro in ack.h.
***********/

char* keeps(const char* str)
{
	char* result;
	result = getcore(strlen(str) + 1);
	if (!result)
		fatal("Out of core");
	return strcpy(result, str);
}

void* getcore(size_t size)
{
	void* retptr;

	retptr = calloc(1, size);
	if (!retptr)
		fatal("Out of memory");
	return retptr;
}

void* changecore(void* ptr, size_t size)
{
	void* retptr;

	retptr = realloc(ptr, size);
	if (!retptr)
		fatal("Out of memory");
	return retptr;
}
