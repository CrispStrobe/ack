/* $Id$ */
/*
 * Implicit FPC PChar <-> string conversions (em_pc PcharConvert) and
 * length(PChar).  A PChar made from a string is a NUL-terminated copy on
 * the heap, so it stays valid after the statement, as a pointer to a
 * literal does in FPC.
 */

#include <stdlib.h>
#include <em_abs.h>
#include "pc.h"

extern void *memcpy(void *, const void *, unsigned);

static char *pc_alloc(int len)
{
	char *p = malloc((size_t)len + 1);
	if (!p)
		_trp(EHEAP);
	return p;
}

/* string literal (len bytes, not terminated) */
char *_lit2pc(const char *s, int len)
{
	char *p = pc_alloc(len);
	memcpy(p, s, (unsigned)len);
	p[len] = '\0';
	return p;
}

/* ShortString: length in element 0 */
char *_ts2pc(const char *ts)
{
	return _lit2pc(ts + 1, (unsigned char)ts[0]);
}

char *_ch2pc(int c)
{
	char *p = pc_alloc(1);
	p[0] = (char)c;
	p[1] = '\0';
	return p;
}

/* PChar -> ShortString (truncated to 255 characters) */
void _pc2ts(const char *p, char *dst)
{
	int n = 0;
	if (p)
		while (n < 255 && p[n])
		{
			dst[n + 1] = p[n];
			n++;
		}
	dst[0] = (char)n;
}

int _pclen(const char *p)
{
	int n = 0;
	if (p)
		while (p[n])
			n++;
	return n;
}
