/*
 * Turbo51 Assign(f, WriteProc) on the 8051 targets: text file f writes
 * through a procedure, one character at a time (ACKCONF_PC_DRIVERS). The
 * compiler passes a procedure that takes the character as an argument
 * (lang/pc/comp/lookup.c, T51DriverName: a thunk for Turbo51's that take
 * it in A); its address is kept in fname, so the file record stays as the
 * compiler lays it out. A program that assigns one also defines _flush as
 * a call of _dflush, so that the library's plain one (flush.c) is not
 * linked: a program without drivers pays nothing for them.
 */

#include <errno.h>
#include <unistd.h>
#include "pc.h"

#if ACKCONF_PC_DRIVERS
void _asgdrv(struct file* f, void (*drv)(int))
{
	f->flags = MAGIC | TXTBIT | WRBIT | EOFBIT | ELNBIT | DRVBIT;
	f->fname = (char*)drv;
	f->ufd = -1;
	f->size = 1;
	f->buflen = 1; /* each character at once */
	f->count = 1;
	f->ptr = f->bufadr;
}

void _dflush(struct file* f)
{
	int n;

	f->ptr = f->bufadr;
	n = f->buflen - f->count;
	if (n <= 0)
		return;
	f->count = f->buflen;
	if (f->flags & DRVBIT)
	{
		/* buflen is 1: one character */
		(*(void (*)(int))f->fname)(*f->bufadr & 0377);
		return;
	}
#if ACKCONF_PC_WRITE_OK
	write(f->ufd, f->bufadr, n);
#else
	{
		int i;

		if ((i = write(f->ufd, f->bufadr, n)) < 0 && errno == EINTR)
			return;
		if (i != n)
			_trp(EWRITE);
	}
#endif
}

/* _dflush where every file is a driver (lang/pc/comp lookup.c): -T
 * programs that write to nothing else */
void _dflush1(struct file* f)
{
	f->ptr = f->bufadr;
	if (f->count == 0)
	{
		f->count = 1;
		(*(void (*)(int))f->fname)(*f->bufadr & 0377);
	}
}
#endif
