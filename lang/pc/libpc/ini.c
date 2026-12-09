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

int _pargc;
char** _pargv;
char** _penvp;

char* _m_lb; /* LB of _m_a_i_n */
struct file* _curfil; /* points to file struct in case of errors */

int _extflc;
struct file** _extfl;

int _fp_hook = 1; /* This is for Minix, but does not harm others */

#if ACKCONF_PC_SMALL_INI
/* INPUT (ufd 0, empty buffer) or OUTPUT (ufd 1, one free byte) */
static void stdfile(struct file* f, unsigned flags, char* name, int ufd)
{
	if (f == (struct file*)0)
		return;
	f->ptr = f->bufadr;
	f->flags = flags;
	f->fname = name;
	f->ufd = ufd;
	f->size = 1;
	f->count = ufd;
	f->buflen = ufd ? 1 : PC_BUFLEN;
}
#endif

void _ini(char *args, int c, struct file **p, char *mainlb)
{
#if !ACKCONF_PC_SMALL_INI
	struct file* f;
#endif

	_pargc = *(int*)args;
	args += sizeof(int);
	_pargv = *(char***)args;
	args += sizeof(char**);
	_penvp = *(char***)args;
	_sig(_catch);
	_extfl = p;
	_extflc = c;
	/* _gto needs the main program's LB for a non-local goto to a
	 * label of the main program, also without program parameters.
	 */
	_m_lb = mainlb;
#if ACKCONF_PC_SMALL_INI
	if (!c)
		return;
	stdfile(_extfl[0], MAGIC | TXTBIT, "INPUT", 0);
	stdfile(_extfl[1], MAGIC | TXTBIT | WRBIT | EOFBIT | ELNBIT, "OUTPUT", 1);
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
