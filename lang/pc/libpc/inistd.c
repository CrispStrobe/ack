/*
 * INPUT and OUTPUT set up apart from _ini, so that a program whose heading
 * names neither links none of it. The compiler calls _inistd after _ini
 * when the heading has input or output; with ACKCONF_PC_SMALL_INI 0, _ini
 * does this itself and _inistd does nothing.
 */

#include "pc.h"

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

void _inistd(void)
{
	if (!_extflc)
		return;
	stdfile(_extfl[0], MAGIC | TXTBIT, "INPUT", 0);
	stdfile(_extfl[1], MAGIC | TXTBIT | WRBIT | EOFBIT | ELNBIT, "OUTPUT", 1);
}
#else
void _inistd(void)
{
}
#endif
