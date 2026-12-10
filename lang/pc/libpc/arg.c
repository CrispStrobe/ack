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
#include "pc.h"

/* The start of every program: its arguments, program-parameter files and
 * LB. _ini (ini.c) adds the run-time error reports; em_pc -T calls this
 * alone. */
void _ini0(char *args, int c, struct file **p, char *mainlb)
{
	_pargc = *(int*)args;
	args += sizeof(int);
	_pargv = *(char***)args;
	args += sizeof(char**);
	_penvp = *(char***)args;
	_extfl = p;
	_extflc = c;
	/* _gto needs the main program's LB for a non-local goto to a
	 * label of the main program, also without program parameters.
	 */
	_m_lb = mainlb;
}

/* function argc:integer; extern; */
/* function argv(i:integer):string; extern; */
/* procedure argshift; extern; */
/* function environ(i:integer):string; extern; */

int argc(void)
{
	return (_pargc);
}

char* argv(int i)
{
	if (i >= _pargc)
		return (0);
	return (_pargv[i]);
}

void argshift(void)
{

	if (_pargc > 1)
	{
		--_pargc;
		_pargv++;
	}
}
