/* $Id$ */
/*
 * (c) copyright 1983 by the Vrije Universiteit, Amsterdam, The Netherlands.
 *
 *          This product is part of the Amsterdam Compiler Kit.
 *
 * Permission to use, sell, duplicate or disclose this software must be
 * obtained in writing. Requests for such permissions may be sent to
 *
 *      Dr. Andrew S. Tanenbaum
 *      Wiskundig Seminarium
 *      Vrije Universiteit
 *      Postbox 7161
 *      1007 MC Amsterdam
 *      The Netherlands
 *
 */

/* Turbo Pascal string functions and procedures other than length(): copy,
 * pos, delete, insert, upcase, inttostr, str, val, paramstr.  A string value
 * is a block whose element 0 holds the length (see tstr.c).
 */

#include "pc.h"

#define	MAXSTRLEN	255

static int slen(char* s)
{
	int n = (unsigned char) s[0];
	return (n > MAXSTRLEN) ? MAXSTRLEN : n;
}

/* copy(s, i, n): the at most n characters of s from position i (1 based) */
void _tcpys(char* dst, int cap, char* s, int len, int i, int n)
{
	int d = 0;
	int k;

	if (i < 1)
		i = 1;
	k = i - 1;
	while (n > 0 && k < len && d < cap)
	{
		dst[++d] = s[k++];
		n--;
	}
	dst[0] = (char) d;
}

/* pos(sub, s): the position of sub in s, or 0 */
int _tpos(char* sub, int subl, char* s, int l)
{
	int i, j;

	if (subl <= 0 || subl > l)
		return 0;
	for (i = 0; i <= l - subl; i++)
	{
		for (j = 0; j < subl; j++)
			if (sub[j] != s[i + j])
				break;
		if (j == subl)
			return i + 1;
	}
	return 0;
}

/* delete(s, i, n): remove n characters from position i */
void _tdels(char* s, int i, int n)
{
	int len = slen(s);
	int j;

	if (i < 1 || n <= 0 || i > len)
		return;
	if (i + n - 1 > len)
		n = len - i + 1;
	for (j = i; j + n <= len; j++)
		s[j] = s[j + n];
	s[0] = (char) (len - n);
}

/* insert(sub, slen, s, i): insert sub into s before position i */
void _tins(char* sub, int subl, char* s, int i)
{
	int len = slen(s);
	int j;

	if (subl <= 0)
		return;
	if (i < 1)
		i = 1;
	if (i > len + 1)
		i = len + 1;
	if (len + subl > MAXSTRLEN)
		subl = MAXSTRLEN - len;
	if (subl <= 0)
		return;
	for (j = len + subl; j >= i + subl; j--)
		s[j] = s[j - subl];
	for (j = 0; j < subl; j++)
		s[i + j] = sub[j];
	s[0] = (char) (len + subl);
}

/* upcase(c) */
int _upc(int c)
{
	if (c >= 'a' && c <= 'z')
		return c - 'a' + 'A';
	return c;
}

/* inttostr(i): a decimal representation, with a leading '-' when negative */
void _its(int v, char* dst)
{
	char buf[3 * sizeof(int) + 2];
	char* p = buf + sizeof(buf);
	unsigned int u;
	int n = 0;

	if (v < 0)
	{
		u = 0U - (unsigned int) v;
		dst[++n] = '-';
	}
	else
		u = (unsigned int) v;
	do
		*--p = '0' + (int) (u % 10U);
	while (u /= 10U);
	while (p < buf + sizeof(buf))
		dst[++n] = *p++;
	dst[0] = (char) n;
}

/* paramstr(i): argument i of the command line, 1 based */
void _pstr(int i, char* dst)
{
	char* p;
	int n = 0;

	p = argv(i);
	if (p != 0)
		while (*p != '\0' && n < MAXSTRLEN)
			dst[++n] = *p++;
	dst[0] = (char) n;
}

/* val(s, v, code): the integer value of s; code is 0 when it parses and the
 * position of the offending character otherwise, in which case v is 0.
 */
void _tvali(char* s, int len, int* v, int* code)
{
	int i = 0;
	int sign = 1;
	unsigned int u = 0;
	int digits = 0;

	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (i < len && (s[i] == '-' || s[i] == '+'))
	{
		if (s[i] == '-')
			sign = -1;
		i++;
	}
	while (i < len && s[i] >= '0' && s[i] <= '9')
	{
		u = u * 10U + (unsigned int) (s[i] - '0');
		digits++;
		i++;
	}
	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (digits == 0 || i < len)
	{
		*v = 0;
		*code = i + 1;
		return;
	}
	*v = (sign < 0) ? -(int) u : (int) u;
	*code = 0;
}

/* val(s, v[, code]) for a LongInt v where it is wider than Integer */
void _tvall(char* s, int len, long* v, int* code)
{
	int i = 0;
	int sign = 1;
	unsigned long u = 0;
	int digits = 0;

	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (i < len && (s[i] == '-' || s[i] == '+'))
	{
		if (s[i] == '-')
			sign = -1;
		i++;
	}
	while (i < len && s[i] >= '0' && s[i] <= '9')
	{
		u = u * 10UL + (unsigned long) (s[i] - '0');
		digits++;
		i++;
	}
	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (digits == 0 || i < len)
	{
		*v = 0;
		*code = i + 1;
		return;
	}
	*v = (sign < 0) ? -(long) u : (long) u;
	*code = 0;
}
