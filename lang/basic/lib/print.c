#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include "bc_io.h"
#include "lib.h"

/* Here all routine to generate terminal oriented output is located */

void _qstmark(void)
{
	/* prompt for terminal input */
	putchar('?');
}

void _nl(void)
{
	_asschn();
	_outnl();
}
/* The decimal digits of i, as sprintf's "%d" writes them, ending at end. */
static char* decimal(char* end, int i)
{
	unsigned u = i < 0 ? -(unsigned)i : (unsigned)i;

	do
		*--end = '0' + u % 10;
	while ((u /= 10) != 0);
	if (i < 0)
		*--end = '-';
	return end;
}

void _prinum(int i)
{
	/* " %d " or "-%d " of -i, without printf (and its float formatting):
	 * at most two signs, the digits, a space and the terminator */
	char buffer[3 * sizeof(int) + 4];
	char* p = buffer + sizeof(buffer) - 2;

	_asschn();
	buffer[sizeof(buffer) - 2] = ' ';
	buffer[sizeof(buffer) - 1] = 0;
	p = decimal(p, i >= 0 ? i : -i);
	*--p = i >= 0 ? ' ' : '-';
	_out(p);
}
void _prstr(String* str)
{
	_asschn();
	if (str == 0)
		_out("<null>");
	else
		_out(str->strval);
}
