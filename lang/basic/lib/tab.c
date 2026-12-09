#include "bc_io.h"
#include "lib.h"

/* TAB and SPC */

extern int _width, _pos;

void _tab(int x)
{
	if (x > _width)
		error(3);
	if (x < _pos)
		_outnl();
	_spc(x - _pos);
}
void _spc(int x)
{
	while (x-- > 0)
		_out(" ");
}
