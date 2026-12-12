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

/* Author: J.W. Stevenson */

#include <unistd.h>
#include "pc.h"

int _pargc;
char** _pargv;
char** _penvp;

char* _m_lb; /* LB of _m_a_i_n */
struct file* _curfil; /* points to file struct in case of errors */

int _extflc;
struct file** _extfl;

/* (set by _ini, ini.c, or by the program itself: em_pc -T) */

#if ACKCONF_PC_EXIT_FLUSH
/* Completes and flushes the files; set by _outcpt, so a program that writes
 * nothing links no file output. */
void (*_pc_exitfl)(void);

void _hlt(int ecode)
{
	if (_pc_exitfl)
		(*_pc_exitfl)();
	_exit(ecode);
}
#else
void _hlt(int ecode)
{
	int i;

	for (i = 0; i < _extflc; i++)
		if (_extfl[i] != (struct file*)0)
			_cls(_extfl[i]);
	_exit(ecode);
}
#endif
