/*
 * _flush on the targets with Turbo51 text-file drivers (ACKCONF_PC_DRIVERS):
 * as in outcpt.c, but a module of its own. A program that uses
 * Assign(f, WriteProc) defines _flush itself (lang/pc/comp/lookup.c), which
 * calls _dflush (drv.c); the library's is then not linked, and a program
 * without drivers pays nothing for them.
 */

#include <errno.h>
#include <unistd.h>
#include "pc.h"

#if ACKCONF_PC_DRIVERS
void _flush(struct file* f)
{
	int n;

	f->ptr = f->bufadr;
	n = f->buflen - f->count;
	if (n <= 0)
		return;
	f->count = f->buflen;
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
#endif
