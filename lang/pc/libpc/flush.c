/*
 * _flush on the targets with Turbo51 text-file drivers (ACKCONF_PC_DRIVERS):
 * the default for programs and units that do not supply a custom flush.
 * A driver assignment can use this entry when no assembler thunk is needed.
 * The compiler can also supply a driver-only flush (drv.c).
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
	if (f->flags & DRVBIT)
	{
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
#endif
