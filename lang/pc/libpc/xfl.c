/*
 * The end-of-program close of the files (ACKCONF_PC_EXIT_FLUSH): _outcpt
 * installs _pcxfl for _hlt. A module of its own: a Turbo51 (-T) program
 * on the 8051 targets ends through _exit and defines an empty _pcxfl
 * (lang/pc/comp), so none of this is linked for it.
 */

#include "pc.h"

#if ACKCONF_PC_EXIT_FLUSH
/* _hlt, through _pc_exitfl: as _cls on every program file, without close */
void _pcxfl(void)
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
