/*
 * write(f, w:n) of a Word where Integer has 16 bits (lang/pc/comp
 * readwrite.c): its value 0..65535 as an unsigned number, without the
 * LongInt writer and its 32-bit division.
 */

#include "pc.h"

void _wsu(int w, unsigned u, struct file* f)
{
	char buf[5]; /* 65535 */
	char* p = &buf[sizeof buf];

	if (w < 0)
		_trp(EWIDTH);
	do
		*--p = '0' + u % 10;
	while (u /= 10);
	_wf(f);
	for (w -= (int)(&buf[sizeof buf] - p); w > 0; w--)
	{
		*f->ptr = ' ';
		_outcpt(f);
	}
	while (p < &buf[sizeof buf])
	{
		*f->ptr = *p++;
		_outcpt(f);
	}
}
