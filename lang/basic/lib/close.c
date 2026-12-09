#include <stdio.h>
#include "bc_io.h"
#include "lib.h"

/* CLOSE (separate from file.c: PRINT does not link fclose) */

void _clochn(int nr)
{
	if (nr < 1 || nr > MAXCHAN || _fdtable[nr].fd == 0)
		error(3);
	fclose(_fdtable[nr].fd);
	_fdtable[nr].fd = 0;
	_fdtable[nr].fname = 0;
}

void _closeall(void)
{
	/* close all open files */
	int i;
	for (i = 1; i <= MAXCHAN; i++)
		if (_fdtable[i].fd)
			_clochn(i);
}
