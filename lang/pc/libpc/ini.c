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

int _fp_hook = 1; /* This is for Minix, but does not harm others */


/* The program's arguments, files and LB: _ini0 (hlt.c); and the trap
 * handler that reports run-time errors, which a program compiled with
 * em_pc -T (Turbo51's lean start) does without. */
void _ini(char *args, int c, struct file **p, char *mainlb)
{
#if !ACKCONF_PC_SMALL_INI
	struct file* f;
#endif

	_ini0(args, c, p, mainlb);
	_sig(_catch);
#if ACKCONF_PC_SMALL_INI
	/* INPUT and OUTPUT: _inistd (inistd.c), which the compiler calls only
	 * when the program heading names one of them */
}
#else
	if (!c)
		return;
	if ((f = _extfl[0]) != (struct file*)0)
	{
		f->ptr = f->bufadr;
		f->flags = MAGIC | TXTBIT;
		f->fname = "INPUT";
		f->ufd = 0;
		f->size = 1;
		f->count = 0;
		f->buflen = PC_BUFLEN;
	}
	if ((f = _extfl[1]) != (struct file*)0)
	{
		f->ptr = f->bufadr;
		f->flags = MAGIC | TXTBIT | WRBIT | EOFBIT | ELNBIT;
		f->fname = "OUTPUT";
		f->ufd = 1;
		f->size = 1;
		f->count = 1;
		f->buflen = f->count;
	}
}
#endif
