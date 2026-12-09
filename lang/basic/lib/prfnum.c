#include <stdio.h>
#include <string.h>
#include "bc_io.h"
#include "lib.h"

/* PRINT and STR$ of a floating-point number, apart from print.c: they link
 * printf's float formatting, which integer and string output do not need. */

void _str(double f, char* buffer)
{
	char* c = buffer;
	int eformat = 0;
	if (f >= 0)
	{
		if (f > 1.0e8)
		{
			eformat = 1;
			sprintf(buffer, " %e", f);
		}
		else
			sprintf(buffer, " %f", f);
		c++;
	}
	else
	{
		if (-f > 1.0e8)
		{
			eformat = 1;
			sprintf(buffer, "-%e", -f);
		}
		else
			sprintf(buffer, "-%f", -f);
	}
	if (!eformat)
	{
		for (; *c && *c != ' '; c++)
			;
		c--;
		while (c > buffer && *c == '0')
		{
			*c = 0;
			c--;
		}
		if (*c == '.')
			*c = 0;
	}
}
void _prfnum(double f)
{
	/* BASIC strings trailing zeroes */
	char buffer[100];
	char* c;

	_asschn();
	c = buffer;
	_str(f, c);
	strcat(buffer, " ");
	_out(buffer);
}
