/*
  (c) copyright 1988 by the Vrije Universiteit, Amsterdam, The Netherlands.
  See the copyright notice in the ACK home directory, in the file "Copyright".
*/

/*
  Module:	default modula-2 trap handler
  Author:	Ceriel J.H. Jacobs
  Version:	$Id$
*/
#include <em_abs.h>
#include <m2_traps.h>
#include <signal.h>
#include "libm2.h"
#ifdef __ACK
#include <ack/plat.h>
#endif
#ifndef ACKCONF_WANT_RUNTIME_ERROR_TEXT
#define ACKCONF_WANT_RUNTIME_ERROR_TEXT 1 /* 0: report errors by number only */
#endif
#ifndef ACKCONF_M2_UNIX_SIGNALS
#define ACKCONF_M2_UNIX_SIGNALS 1
#endif
#ifndef ACKCONF_M2_NO_ARGS
#define ACKCONF_M2_NO_ARGS 0 /* 1: argc is always 0 (head_m2.e) */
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

	           { M2_TOOLARGE, "stack size of process too large" },
	           { M2_TOOMANY, "too many nested traps + handlers" },
	           { M2_NORESULT, "no RETURN from function procedure" },
	           { M2_UOVFL, "cardinal overflow" },
	           { M2_FORCH, "(warning) FOR-loop control variable was changed in the body" },
	           { M2_UUVFL, "cardinal underflow" },
	           { M2_INTERNAL, "internal error; ask an expert for help" },
	           { M2_UNIXSIG, "got a unix signal" },
	           { -1, 0 } };
#else
/* The default numeric trap diagnostic does not need the public Traps module,
 * whose open-array Message implementation reserves two 256-byte buffers.
 * Keep the same filename/line prefix and numeric message, streamed directly.
 */
#undef LINO
#undef FILN
extern int LINO(void);
extern char* FILN(void);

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

static void report_number(int number)
{
	char buffer[3 * sizeof(unsigned int) + 1];
	char* p = buffer + sizeof(buffer);
	unsigned int magnitude = number < 0 ? 0U - (unsigned int)number : number;
	do
		*--p = '0' + magnitude % 10;
	while (magnitude /= 10);
	if (number < 0)
		*--p = '-';
	write(2, p, (int)(buffer + sizeof(buffer) - p));
}
#endif

void catch (int trapno)
{
#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
	struct errm* ep = &errors[0];
	char buf[20];
	char *p, *s;

	while (ep->trapno != trapno && ep->errmes != 0)
		ep++;
	if (p = ep->errmes)
	{
		while (*p)
			p++;
		_Traps__Message(ep->errmes, 0, (int)(p - ep->errmes), 1);
	}
	else
	{
		int i = trapno;
		static char q[] = "error number xxxxxxxxxxxxx";

		p = &q[13];
		s = buf;
		if (i < 0)
		{
			i = -i;
			*p++ = '-';
		}
		do
			*s++ = i % 10 + '0';
		while (i /= 10);
		while (s > buf)
			*p++ = *--s;
		*p = 0;
		_Traps__Message(q, 0, (int)(p - q), 1);
	}
#else

#if ACKCONF_WANT_RUNTIME_SOURCE_CONTEXT
	char* name = FILN();
	int line = LINO();
	if (name)
	{
		report_text("\"");
		report_text(name);
		report_text("\"");
	}
#if !ACKCONF_M2_NO_ARGS
	else if (argc > 0 && argv)
		report_text(argv[0]);
#endif
	if (line)
	{
		report_text(", line ");
		report_number(line);
	}
#endif
	report_text(": error number ");
	report_number(trapno);
	report_text("\n");
#endif
#if ACKCONF_M2_UNIX_SIGNALS && !defined(__em24) && !defined(__em44) && !defined(__em22)
	if (trapno == M2_UNIXSIG)
	{
		extern int __signo;
		signal(__signo, SIG_DFL);
		_cleanup();
		kill(getpid(), __signo);
		_exit(trapno + 1);
	}
#endif
	if (trapno != M2_FORCH)
	{
		_cleanup();
		_exit(trapno + 1);
	}
	/* as SIG(catch), without linking SIG */
	handler = catch;
}
