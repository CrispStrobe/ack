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

void _wsb(int w, int b, struct file* f)
{
	if (b)
		_wss(w, 4, "true", f);
	else
		_wss(w, 5, "false", f);
}

void _wrb(int b, struct file* f)
{
	_wsb(5, b, f);
}

/* Turbo51 (-T on the 8051 targets, lang/pc/comp readwrite.c): TRUE and
 * FALSE, in as many characters as they need or right-aligned in w */
void _wsbt(int w, int b, struct file* f)
{
	if (b)
		_wstrin(w, 4, "TRUE", f);
	else
		_wstrin(w, 5, "FALSE", f);
}
