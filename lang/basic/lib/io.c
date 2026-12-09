#include "bc_io.h"
#include "lib.h"

/* dtrg --- this originally used sgtty.h to do clever tty manipulation.
 * Strictly this should be converted to use termios, but for simplicity
 * we're going to stick with plain stdio for now. */

/* BASIC has some nasty io characteristics */

#define MAXWIDTH 255

int _width = 75, _pos = 0;

void _out(char* str)
{
	int pos;

	if (_chann == -1)
		pos = _pos;
	else
		pos = _fdtable[_chann].pos;
	while (*str)
	{
		if (pos >= _width)
		{
			_outnl();
			pos = 0;
		}
		fputc(*str++, _chanwr);
		pos++;
	}
	if (_chann == -1)
		_pos = pos;
	else
		_fdtable[_chann].pos = pos;
}

void _outnl(void)
{
	fputc('\n', _chanwr);
	if (_chann == -1)
		_pos = 0;
	else
		_fdtable[_chann].pos = 0;
}
