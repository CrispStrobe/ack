#include "bc_io.h"
#include "lib.h"

/* Line input (separate from io.c: output alone does not link fgetc) */

extern int _pos;

void _in(char* buf)
{
	int holder;
	char* c;
	int pos;
	if (_chann == -1)
	{
		pos = _pos;
	}
	else
		pos = _fdtable[_chann].pos;
	c = buf;
	while ((holder = fgetc(_chanrd)) != EOF && holder != '\n')
	{
		*c = holder;
		if (_chann == -1)
			putchar(holder);
		c++;
		pos++;
	}
	*c = 0;
	if (_chann == -1)
	{
		_pos = pos;
	}
	else
		_fdtable[_chann].pos = pos;
}
