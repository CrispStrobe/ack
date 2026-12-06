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

/* Turbo Pascal strings.  A string value is a block of bytes of which the
 * first holds the current length (0..255) and the following ones hold the
 * characters; the compiler passes its address.  The declared capacity of a
 * string variable is not passed: assignment truncates at the capacity, which
 * the compiler knows, and the runtime routines below work on the current
 * length alone.
 */

#include "pc.h"

#define	MAXSTRLEN	255

/* dst[1..cap] := src[0..srclen-1], truncated to cap; dst[0] := the number of
 * characters copied.
 */
void _tasc(char* dst, int cap, char* src, int srclen)
{

	if (srclen < 0)
		srclen = 0;
	if (srclen > cap)
		srclen = cap;
	dst[0] = (char) srclen;
	while (--srclen >= 0)
		dst[srclen + 1] = src[srclen];
}

/* Lexicographic comparison of two strings of the given lengths; returns
 * -1, 0 or 1, so that the compiler's comparison operators apply.
 */
int _tcmp(char* a, int alen, char* b, int blen)
{
	int i, n;

	if (alen < 0)
		alen = 0;
	if (blen < 0)
		blen = 0;
	n = (alen < blen) ? alen : blen;
	for (i = 0; i < n; i++)
	{
		if ((unsigned char) a[i] < (unsigned char) b[i])
			return (-1);
		if ((unsigned char) a[i] > (unsigned char) b[i])
			return (1);
	}
	if (alen == blen)
		return (0);
	return (alen < blen) ? -1 : 1;
}

/* Concatenation: dst := a followed by b, truncated at the maximum string
 * length.
 */
void _tcc(char* dst, char* a, int alen, char* b, int blen)
{
	int i, n = 0;

	if (alen < 0)
		alen = 0;
	if (blen < 0)
		blen = 0;
	for (i = 0; i < alen && n < MAXSTRLEN; i++)
		dst[++n] = a[i];
	for (i = 0; i < blen && n < MAXSTRLEN; i++)
		dst[++n] = b[i];
	dst[0] = (char) n;
}

/* readln(f, s): read the rest of the line into the string, truncating at its
 * capacity.  The characters beyond the capacity are still consumed.
 */
void _rds(struct file* f, char* s, int cap)
{
	int n = 0;

	_rf(f);
	while ((f->flags & ELNBIT) == 0)
	{
		if (n < cap)
			s[++n] = *f->ptr;
		_incpt(f);
	}
	s[0] = (char) n;
}

/* dst += src : append src to the Turbo Pascal string dst */
void _tapp(char* dst, int cap, char* src, int srclen)
{
	int cur = (unsigned char) dst[0];

	if (srclen < 0)
		srclen = 0;
	if (cur > cap)
		cur = cap;
	if (cur + srclen > cap)
		srclen = cap - cur;
	{
		int i;

		for (i = 0; i < srclen; i++)
			dst[cur + 1 + i] = src[i];
	}
	dst[0] = (char) (cur + srclen);
}
