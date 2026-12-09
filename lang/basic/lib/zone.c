#include "bc_io.h"
#include "lib.h"

/* PRINT , (separate from io.c: PRINT ; does not link it) */

extern int _width, _pos;
int _zonewidth = 15;

void _zone(void)
{
	/* go to next zone */
	int pos;
	if (_chann == -1)
		pos = _pos;
	else
		pos = _fdtable[_chann].pos;
	do
	{
		fputc(' ', _chanwr);
		pos++;
		if (pos == _width)
		{
			_outnl();
			pos = 0;
			break;
		}
	} while (pos % _zonewidth != 0);
	if (_chann == -1)
		_pos = pos;
	else
		_fdtable[_chann].pos = pos;
}
