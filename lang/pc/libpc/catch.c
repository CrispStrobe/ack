/* $Id$ */
/*
 * (c) copyright 1983 by the Vrije Universiteit, Amsterdam, The Netherlands.
 *
 *          This product is part of the Amsterdam Compiler Kit.
 *
 * Permission to use, sell, duplicate or disclose this software must be
 * obtained in writing. Requests for such permissions may be sent to
 *
 *      Dr. Andrew S. Tanenbaum
 *      Wiskundig Seminarium
 *      Vrije Universiteit
 *      Postbox 7161
 *      1007 MC Amsterdam
 *      The Netherlands
 *
 */

#include <stdlib.h>
#include <errno.h>
#include <unistd.h>
#include <em_abs.h>
#include "pc.h"
#ifdef __ACK
#include <ack/plat.h>
#endif
#ifndef ACKCONF_WANT_RUNTIME_ERROR_TEXT
#define ACKCONF_WANT_RUNTIME_ERROR_TEXT 1 /* 0: report errors by number only */
#endif
#ifndef ACKCONF_WANT_RUNTIME_SOURCE_CONTEXT
#define ACKCONF_WANT_RUNTIME_SOURCE_CONTEXT 1
#endif

#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
static struct errm
{
	int trapno;
	char* errmes;
} errors[] = {
	{ EARRAY, "array bound error" },
	{ ERANGE, "range bound error" },
	{ ESET, "set bound error" },
	{ EIOVFL, "integer overflow" },
	{ EFOVFL, "real overflow" },
	{ EFUNFL, "real underflow" },
	{ EIDIVZ, "divide by 0" },
	{ EFDIVZ, "divide by 0.0" },
	{ EIUND, "undefined integer" },
	{ EFUND, "undefined real" },
	{ ECONV, "conversion error" },

	{ ESTACK, "stack overflow" },
	{ EHEAP, "heap overflow" },
	{ EILLINS, "illegal instruction" },
	{ EODDZ, "illegal size argument" },
	{ ECASE, "case error" },
	{ EMEMFLT, "addressing non existent memory" },
	{ EBADPTR, "bad pointer used" },
	{ EBADPC, "program counter out of range" },
	{ EBADLAE, "bad argument of lae" },
	{ EBADMON, "bad monitor call" },
	{ EBADLIN, "argument if LIN too high" },
	{ EBADGTO, "GTO descriptor error" },

	{ EARGC, "more args expected" },
	{ EEXP, "error in exp" },
	{ ELOG, "error in ln" },
	{ ESQT, "error in sqrt" },
	{ EASS, "assertion failed" },
	{ EPACK, "array bound error in pack" },
	{ EUNPACK, "array bound error in unpack" },
	{ EMOD, "only positive j in 'i mod j'" },
	{ EBADF, "file not yet open" },
	{ EFREE, "dispose error" },
	{ EFUNASS, "function not assigned" },
	{ EWIDTH, "illegal field width" },

	{ EWRITEF, "not writable" },
	{ EREADF, "not readable" },
	{ EEOF, "end of file" },
	{ EFTRUNC, "truncated" },
	{ ERESET, "reset error" },
	{ EREWR, "rewrite error" },
	{ ECLOSE, "close error" },
	{ EREAD, "read error" },
	{ EWRITE, "write error" },
	{ EDIGIT, "digit expected" },
	{ EASCII, "non-ASCII char read" },
	{ -1, 0 }
};
#endif

/* Stream diagnostics: a trap can arrive with almost no stack left, especially
 * on small targets. Do not copy filenames or construct a 100-byte message and
 * an array of pointers before writing it. */
static void report_text(const char* text)
{
	const char* end;
	if (!text)
		return;
	end = text;
	while (*end)
		end++;
	write(2, text, (int)(end - text));
}

static void report_number(unsigned int number, int negative)
{
	char buffer[3 * sizeof(unsigned int) + 1];
	char* p = buffer + sizeof(buffer);
	do
		*--p = '0' + number % 10;
	while (number /= 10);
	if (negative)
		*--p = '-';
	write(2, p, (int)(buffer + sizeof(buffer) - p));
}

void _catch(unsigned int erno)
{
#if ACKCONF_WANT_RUNTIME_SOURCE_CONTEXT
	unsigned int line = LINO;
#endif
#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
	struct errm* ep = &errors[0];
	while (ep->trapno != erno && ep->errmes != 0)
		ep++;
#endif
#if ACKCONF_WANT_RUNTIME_SOURCE_CONTEXT
	report_text(FILN ? FILN : (_pargv ? _pargv[0] : 0));
	if (line)
	{
		report_text(", ");
		report_number(line, 0);
	}
#endif
	report_text(": ");
	if ((erno & ~037) == 0140 && _curfil && (_curfil->flags & 0377) == MAGIC)
	{
		report_text("file ");
		report_text(_curfil->fname);
		report_text(": ");
	}
#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
	if (ep->errmes)
		report_text(ep->errmes);
	else
#endif
	{
		int negative = (int)erno < 0;
		report_text("error number ");
		report_number(negative ? 0U - erno : erno, negative);
	}
	report_text("\n");
	_exit(erno + 1);
}
