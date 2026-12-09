#include <stdio.h>
#include "bc_io.h"
#include "lib.h"

/* INKEY$, apart from io.c: its string result links the string runtime and
 * the allocator, which PRINT and INPUT do not need. */

String* _inkey(void)
{
	int c;
	char buf[2];

	fflush(_chanwr);
	c = fgetc(stdin);
	if (c == EOF)
		return _newstr("");
	buf[0] = (char)c;
	buf[1] = 0;
	return _newstr(buf);
}
