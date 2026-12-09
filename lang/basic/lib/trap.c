#include <stdlib.h>
#include <stdio.h>
#include <signal.h>
#include <setjmp.h>
#include "lib.h"
#ifdef __ACK
#include <ack/plat.h>
#endif
#ifndef ACKCONF_WANT_RUNTIME_ERROR_TEXT
#define ACKCONF_WANT_RUNTIME_ERROR_TEXT 1
#endif
#ifndef ACKCONF_BASIC_EM_TRAPS
#define ACKCONF_BASIC_EM_TRAPS 0
#endif

#ifndef NSIG
#define NSIG _NSIG
#endif

/* Trap handling */
int _trpline; /* BASIC return label */
jmp_buf trpbuf;

/* Only ON ERROR sets a trap line, so only a program with ON ERROR links
 * longjmp: _trap reaches it through this pointer, which _trpset and
 * _settrap set (and which the link-time procedure gc can follow). */
static void trpjump(int line)
{
	longjmp(trpbuf, line);
}
static void (*_trpjump)(int);

void _trpset(int nr)
{
	/*debug  printf("trap set to %d\n",nr);*/
	_trpline = nr;
	_trpjump = trpjump;
}
void _trpfatal(int i)
{
	extern int _errsym, _erlsym;

	_errsym = i;
	_setline();
	if (_trpline == 0)
#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
		printf("LINE %d: FATAL ERROR: trap %d\n", _erlsym, i);
#else
		_basic_report(i, 1);
#endif
#ifdef DEBUG
	printf("trap occurred %d return %d\n", i, _trpline);
#endif
	_trap();
}

#if ACKCONF_BASIC_EM_TRAPS
/* On the bare-metal EM monitor, _ini_trp always installs the same handler
 * for every C signal. Dispatch the monitor's fixed trap-to-signal mapping
 * directly rather than reserve a generic 16-handler table. Unmapped traps
 * still fall through _setsig to the previously installed EM handler.
 * This is the same mapping as plat/em/libsys/signal.c, not a new trap ABI. */
#include <em_abs.h>
extern void _setsig(int (*handler)(int));

static int monitor_trap(int trapno)
{
	int signo;
	/* An EM case table would itself consume scarce xdata. These fixed tests
	 * preserve the mapping without a table in program data. */
	if (trapno == EFOVFL || trapno == EFUNFL || trapno == EFDIVZ || trapno == EFUND)
		signo = SIGFPE;
	else if (trapno == ESTACK || trapno == EHEAP || trapno == EMEMFLT)
		signo = SIGSEGV;
	else if (trapno == EBADPTR)
		signo = SIGBUS;
	else if (trapno == EBADMON)
		signo = SIGSYS;
	else
		return 0;
	_trpfatal(signo);
	return 1;
}
#endif

void _ini_trp(void)
{
	/* initialize trap routines */
#if ACKCONF_BASIC_EM_TRAPS
	static int initialized;
	if (!initialized)
	{
		initialized = 1;
		_setsig(monitor_trap);
	}
#else
	int i;

	for (i = 0; i < NSIG; i++)
		signal(i, _trpfatal);
#endif
}

void _settrap(int nr)
{
	_trpline = nr;
	_trpjump = trpjump;
}
void _trap(void)
{
	int line;

	if (_trpline == 0)
		exit(-1);
	line = _trpline;
	_trpline = 0; /* should be reset by user */
	_ini_trp();
	(*_trpjump)(line);
}
