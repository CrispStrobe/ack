#include <stdio.h>
#include "bc_io.h"
#include "lib.h"

Filedesc _fdtable[MAXCHAN + 1];
/* BASIC file descriptor table */
/* Channel assignment:
   -1		terminal IO
    0		DATA statements (in the program, see read.c)
    1-MAXCHAN	user files
*/

int _chann = -1;
FILE* _chanrd = stdin;
FILE* _chanwr = stdout;

void _setchan(int index)
{
#ifdef DEBUG
	printf("setchannel %d\n", index);
#endif
	if (_chanwr && (_chann == -1 || (_chann >= 1 && _chann <= MAXCHAN && _fdtable[_chann].mode != IMODE)))
		fflush(_chanwr);
	if (index == -1)
	{
		_chann = -1;
		_chanrd = stdin;
		_chanwr = stdout;
		return;
	}
	if (index < 0 || index > MAXCHAN)
		error(27);
	_chann = index;
	if (index == 0)
	{
		/* DATA: read from the program (read.c), not a file */
		_chanrd = 0;
		_chanwr = stdout;
		return;
	}
	_chanrd = _chanwr = _fdtable[index].fd;
}

void _asschn(void)
{
#ifdef DEBUG
	printf("_asschn %d\n", _chann);
#endif
	if (_chann == -1)
		return;
#ifdef DEBUG
	printf(" file %d\n", _fdtable[_chann].fd);
#endif
	if (_chann < 0 || _chann > MAXCHAN)
		error(27);
	if (_fdtable[_chann].fd == 0)
		error(39);
	if (feof(_fdtable[_chann].fd))
		error(2);
}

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
