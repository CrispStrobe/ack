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

#ifndef NSIG
#define NSIG _NSIG
#endif

/* Trap handling */
int _trpline; /* BASIC return label */
jmp_buf trpbuf;

void _trpset(int nr)
{
	/*debug  printf("trap set to %d\n",nr);*/
	_trpline = nr;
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

void _ini_trp(void)
{
	/* initialize trap routines */
	int i;

	for (i = 0; i < NSIG; i++)
		signal(i, _trpfatal);
}

void _settrap(int nr)
{
	_trpline = nr;
}
void _trap(void)
{
	int line;

	if (_trpline == 0)
		exit(-1);
	line = _trpline;
	_trpline = 0; /* should be reset by user */
	_ini_trp();
	longjmp(trpbuf, line);
}
