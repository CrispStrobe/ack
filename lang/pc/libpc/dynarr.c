/* $Id$ */
/*
 * Dynamic array and Turbo/FPC compatibility runtime helpers for libpc.
 */

#include <stdlib.h>
#include <time.h>
#include "pc.h"

extern double _exp(double x);
extern double _log(double x);

static void da_zero(char *p, size_t n)
{
	while (n--)
		*p++ = 0;
}

static void da_copy(char *dst, const char *src, size_t n)
{
	if (dst < src)
	{
		while (n--)
			*dst++ = *src++;
	}
	else if (dst > src)
	{
		dst += n;
		src += n;
		while (n--)
			*--dst = *--src;
	}
}

/* Dynamic array layout: an 8-byte aligned header precedes element 0 so the
 * returned pointer is 8-byte aligned on all 16- and 32-bit targets.
 * The element count is stored in the first int of the header.
 */
#define DYNARR_HDR 8

int _dalen(void *p)
{
	if (!p)
		return 0;
	return *(int *)((char *)p - DYNARR_HDR);
}

void _daset(void **pp, int newlen, int elemsz)
{
	void *oldp = *pp;
	int oldlen = oldp ? *(int *)((char *)oldp - DYNARR_HDR) : 0;
	char *raw;
	void *newp;
	size_t nbytes, copybytes;

	if (elemsz <= 0)
		elemsz = 1;
	if (newlen <= 0)
	{
		if (oldp)
			free((char *)oldp - DYNARR_HDR);
		*pp = (void *)0;
		return;
	}
	if (newlen == oldlen && oldp)
		return;

	nbytes = (size_t)newlen * (size_t)elemsz;
	raw = (char *)malloc(DYNARR_HDR + nbytes);
	if (!raw)
		return;
	*(int *)raw = newlen;
	newp = raw + DYNARR_HDR;

	if (oldp && oldlen > 0)
	{
		int keep = (oldlen < newlen) ? oldlen : newlen;
		copybytes = (size_t)keep * (size_t)elemsz;
		da_copy((char *)newp, (const char *)oldp, copybytes);
		if (nbytes > copybytes)
			da_zero((char *)newp + copybytes, nbytes - copybytes);
		free((char *)oldp - DYNARR_HDR);
	}
	else
	{
		da_zero((char *)newp, nbytes);
	}
	*pp = newp;
}

void _daset2(void **pp, int n1, int n2, int elemsz)
{
	int oldn1 = _dalen(*pp);
	void **arr;
	int i;

	if (oldn1 > n1 && *pp)
	{
		arr = (void **)*pp;
		for (i = (n1 > 0 ? n1 : 0); i < oldn1; i++)
			_daset(&arr[i], 0, elemsz);
	}
	_daset(pp, n1, (int)sizeof(void *));
	if (n1 > 0 && *pp)
	{
		arr = (void **)*pp;
		for (i = 0; i < n1; i++)
			_daset(&arr[i], n2, elemsz);
	}
}

void _pfillchar(void *p, int count, int val)
{
	char *cp = (char *)p;
	char b = (char)(val & 0xff);
	while (count-- > 0)
		*cp++ = b;
}

void _pmove(void *src, void *dst, int count)
{
	if (count > 0)
		da_copy((char *)dst, (const char *)src, (size_t)count);
}

int _tlowc(int c)
{
	if (c >= 'A' && c <= 'Z')
		return c - 'A' + 'a';
	return c;
}

void _tlows(char *dst, int cap, char *s, int len)
{
	int i, n = (len < cap) ? len : cap;
	for (i = 0; i < n; i++)
		dst[i + 1] = (char)_tlowc((unsigned char)s[i]);
	dst[0] = (char)n;
}

void _tups(char *dst, int cap, char *s, int len)
{
	int i, n = (len < cap) ? len : cap;
	for (i = 0; i < n; i++)
	{
		int c = (unsigned char)s[i];
		if (c >= 'a' && c <= 'z')
			c = c - 'a' + 'A';
		dst[i + 1] = (char)c;
	}
	dst[0] = (char)n;
}

int _sti(char *s, int len)
{
	int i = 0, neg = 0, val = 0;

	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (i < len && (s[i] == '+' || s[i] == '-'))
	{
		if (s[i] == '-')
			neg = 1;
		i++;
	}
	while (i < len && s[i] >= '0' && s[i] <= '9')
	{
		val = val * 10 + (s[i] - '0');
		i++;
	}
	return neg ? -val : val;
}

int _pfloor(double x)
{
	int i = (int)x;
	if ((double)i > x)
		i--;
	return i;
}

int _pceil(double x)
{
	int i = (int)x;
	if ((double)i < x)
		i++;
	return i;
}

double _ppow(double base, double ex)
{
	if (ex == 0.0)
		return 1.0;
	if (base == 0.0)
		return 0.0;
	if (base > 0.0)
		return _exp(ex * _log(base));
	{
		int ei = (int)ex;
		if ((double)ei == ex)
		{
			double r = _exp(ex * _log(-base));
			return (ei & 1) ? -r : r;
		}
	}
	return 0.0;
}

int _gettick(void)
{
	return (int)((unsigned long)time((time_t *)0) * 1000UL);
}

int _stidef(char *s, int len, int defval)
{
	int i = 0, neg = 0, val = 0, digits = 0;

	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (i < len && (s[i] == '+' || s[i] == '-'))
	{
		if (s[i] == '-')
			neg = 1;
		i++;
	}
	while (i < len && s[i] >= '0' && s[i] <= '9')
	{
		val = val * 10 + (s[i] - '0');
		digits++;
		i++;
	}
	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (!digits || i < len)
		return defval;
	return neg ? -val : val;
}
