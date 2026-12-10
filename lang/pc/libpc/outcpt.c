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

#include <stdlib.h>
#include <errno.h>
#include <unistd.h>
#include "pc.h"

#if !ACKCONF_PC_DRIVERS
/* with drivers, in a module of its own (flush.c): a program that assigns
 * one defines _flush itself (drv.c) */
void _flush(struct file* f)
{
	int i, n;

	f->ptr = f->bufadr;
	n = f->buflen - f->count;
	if (n <= 0)
		return;
	f->count = f->buflen;
	if ((i = write(f->ufd, f->bufadr, n)) < 0 && errno == EINTR)
		return;
	if (i != n)
		_trp(EWRITE);
}
#endif

#if ACKCONF_PC_EXIT_FLUSH
/* Here rather than in cls.c: a program that writes links it with _outcpt,
 * and _hlt calls it only through _pc_exitfl. */
void _xcls(struct file* f)
{
	if ((f->flags & WRBIT) == 0)
		return;
	if ((f->flags & (TXTBIT | ELNBIT)) == TXTBIT)
	{
#ifdef CPM
		*f->ptr = '\r';
		_outcpt(f);
#endif
		*f->ptr = '\n';
		_outcpt(f);
	}
	_flush(f);
}

/* _hlt, through _pc_exitfl: as _cls on every program file, without close */
static void exitfl(void)
{
	int i;
	struct file* f;

	for (i = 0; i < _extflc; i++)
		if ((f = _extfl[i]) != (struct file*)0 && (f->flags & 0377) == MAGIC)
		{
			_curfil = f;
			_xcls(f);
		}
}
#endif

void _outcpt(struct file* f)
{
#if ACKCONF_PC_EXIT_FLUSH
	_pc_exitfl = exitfl;
#endif

	f->flags &= ~ELNBIT;
	f->ptr += f->size;
	if ((f->count -= f->size) <= 0)
		_flush(f);
}
