/*
 * fltfmt.c - %e %f %g for the i51 formatter (i51/doprnt.c)
 *
 * The formatter of the i51 platforms passes its floating conversions
 * here. This member is in libfp.a, searched before libc.a; the C compiler (cemcom.ansi -F) references _doprnt_flt from
 * every file that passes a floating value to a variadic function, so
 * that such a program links it. Any other program gets the stub in
 * libc.a (fltstub.c) and no float code at all.
 *
 * A double here is an IEEE single (4 bytes). Its exact value, m * 2^e
 * with m < 2^24, is held as a fixed-point number of NB bytes: the binary
 * point after byte bp, so the fraction (up to 149 bits) and the integer
 * part (up to 128 bits) never need more bytes than these at once. Digits
 * are made from that number exactly, by dividing the integer part by 10
 * and multiplying the fraction by 10; rounding is to nearest, ties to
 * even, as from an exact conversion. Nothing here uses floating-point
 * arithmetic, so no float runtime is linked with it.
 *
 * _doprnt_flt()'s locals are static and its arguments in _doprnt_fa, and
 * the number is in the integer formatter's digit buffer: the parts with
 * 256 bytes of xdata have little room for EM frames (none of this is
 * entered twice at once). The digits are put out in _doprnt_flt itself,
 * not in a procedure of their own, for the same reason.
 *
 * The digits are made twice: a first pass finds how the cut digits round
 * (and so the length of the item, for its width); a second makes them
 * again and puts them out. No digit buffer is needed.
 */

#include <stdio.h>
#include <stdarg.h>
#include "doprnt.h"

#if ACKCONF_WANT_STDIO

#if _EM_DSIZE != 4
#error fltfmt.c formats 4-byte doubles only
#endif

#define NB 20

#define nb _doprnt_buf /* the number, least significant byte first */
static unsigned char bp; /* the bytes below the binary point */
static unsigned long bits; /* |value|, as the bits of an IEEE single */
static int fpos; /* the position of the next fraction digit */
static unsigned char rem; /* nonzero digits divided off the integer part */
static int last9;
static unsigned char up; /* the round of scan() */

/* The number from bits. */
static void
load(void)
{
	unsigned long m;
	int e;
	unsigned char i;

	m = bits & 0x7FFFFFL;
	e = (int)(bits >> 23);
	if (e)
		m |= 0x800000L;
	else
		e = 1;
	e -= 150; /* the value is m * 2^e */
	bp = 0;
	if (e < 0)
		bp = (unsigned char)((7 - e) >> 3);
	e += 8 * bp; /* the bit of m's lowest bit above nb[0] */
	m <<= e & 7;
	for (i = 0; i < NB; i++)
		nb[i] = 0;
	for (i = (unsigned char)(e >> 3); m; i++, m >>= 8)
		nb[i] = (unsigned char)m;
	fpos = -1;
}

/* Divides the integer part by 10; returns the remainder. */
static unsigned char
div10(void)
{
	unsigned int r;
	unsigned char i;

	r = 0;
	for (i = NB; i-- > bp;)
	{
		r = (r << 8) | nb[i];
		nb[i] = (unsigned char)(r / 10);
		r %= 10;
	}
	return (unsigned char)r;
}

/* Multiplies the fraction by 10; returns the digit that leaves it. */
static unsigned char
mul10(void)
{
	unsigned int c;
	unsigned char i;

	c = 0;
	for (i = 0; i < bp; i++)
	{
		c += nb[i] * 10;
		nb[i] = (unsigned char)c;
		c >>= 8;
	}
	return (unsigned char)c;
}

/* Which parts of the number are not zero: 1 the fraction, 2 the integer
 * part. */
static unsigned char
nonzero(void)
{
	unsigned char i, r;

	r = 0;
	for (i = 0; i < NB; i++)
		if (nb[i])
			r |= i < bp ? 1 : 2;
	return r;
}

/* The digit at decimal position pos (0 is units, -1 tenths). Positions
 * below 0 must be asked for in descending order after load(). */
static unsigned char
digit(int pos)
{
	unsigned char d;

	d = 0;
	if (pos >= 0)
	{
		load();
		rem = 0;
		while (pos--)
			rem |= div10();
		return div10();
	}
	while (fpos >= pos)
	{
		d = mul10();
		fpos--;
	}
	return d;
}

/* The number of digits of the integer part. */
static int
intdigits(void)
{
	unsigned char n;

	n = 0;
	load();
	while (nonzero() & 2)
	{
		div10();
		n++;
	}
	return n;
}

/* The position of the first nonzero digit (0 for zero). */
static int
firstdigit(int n)
{
	signed char p;

	p = 0;
	if (n)
		return n - 1;
	if (bits)
	{
		load();
		do
			p--;
		while (!mul10());
	}
	return p;
}

/* Rounds cnt digits from position top: up (nonzero if the digits round
 * up) and last9 (the index of the last digit that is not 9, -1 if none:
 * then rounding up carries out, to a leading 1). Returns the index of
 * the last nonzero digit after rounding (-1 if none). */
static int
scan(int top, int cnt)
{
	int i, nz;
	unsigned char d, r;

	nz = -1;
	d = 0;
	load();
	last9 = -1;
	for (i = 0; i < cnt; i++)
	{
		d = digit(top - i);
		if (d != 9)
			last9 = i;
		if (d)
			nz = i;
	}
	r = digit(top - cnt);
	if (r == 5)
	{
		/* digit() leaves the rest: the fraction (and below position 0
		 * what was divided off) */
		r += (nonzero() & 1) || (top - cnt >= 0 && rem) || (d & 1);
	}
	up = r > 5;
	return up ? last9 : nz;
}

static void
out_n(int c, int n)
{
	while (--n >= 0)
		_doprnt_out(c);
}

#define c _doprnt_fa.c
#define flags _doprnt_fa.flags
#define width _doprnt_fa.width
#define precision _doprnt_fa.precision

void _doprnt_flt(void)
{
	static int cnt, nint, nfrac, len, x, pad;
	static signed char top;
	static unsigned char sign, carry, n, point, trim;
	static const char* special;

	bits = *(unsigned long*)&_doprnt_fa.v;
	sign = trim = 0;
	special = NULL;
	if (bits & 0x80000000L)
		sign = '-';
	else if (flags & FL_SIGN)
		sign = '+';
	else if (flags & FL_SPACE)
		sign = ' ';
	bits &= 0x7FFFFFFFL;
	if (precision < 0)
		precision = 6;
	if (bits >= 0x7F800000L)
	{
		special = bits == 0x7F800000L ? "infINF" : "nanNAN";
		if (c < 'a')
			special += 3;
		flags &= ~FL_ZEROFILL;
		len = 3;
	}
	else
	{
		n = intdigits();
		/* %g: precision significant digits (at least 1); %e's form for
		 * an exponent x (after rounding) below -4 or not below that
		 * precision, else %f's; trailing zeroes removed without '#'. */
		x = c | 0x20;
		if (x == 'g')
		{
			if (!precision)
				precision = 1;
			top = firstdigit(n);
			scan(top, precision);
			x = top + (up && last9 < 0);
			if (x < -4 || x >= precision)
			{
				x = 'e';
				c -= 'g' - 'e';
				precision--;
			}
			else
			{
				precision -= 1 + x;
				x = 'f';
			}
			trim = !(flags & FL_ALT);
		}
		if (x == 'e')
		{
			top = firstdigit(n);
			cnt = precision + 1;
		}
		else
		{
			top = n ? n - 1 : 0;
			cnt = top + 1 + precision;
		}
		x = scan(top, cnt); /* the last nonzero digit */
		carry = up && last9 < 0;
		/* Digits shown: nint before the point, nfrac after it (which
		 * the trim removes after the last nonzero one). */
		if (c == 'e' || c == 'E')
		{
			nint = 1;
			top += carry;
		}
		else
			nint = top + 1 + carry;
		nfrac = precision;
		if (trim)
		{
			nfrac = x + 1 - nint + carry;
			if (carry || nfrac < 0)
				nfrac = 0;
		}
		point = nfrac || (flags & FL_ALT);
		len = nint + point + nfrac;
		if ((c | 0x20) == 'e')
			len += 4; /* e+dd: |exponent| < 100 for 4-byte doubles */
	}
	if (sign)
		len++;

	/* the fill as in doprnt.c */
	pad = width > len ? width - len : 0;
	if (!(flags & (FL_LJUST | FL_ZEROFILL)))
		out_n(' ', pad);
	if (sign)
		_doprnt_out(sign);
	if (flags & FL_ZEROFILL)
		out_n('0', pad);
	if (special)
	{
		_doprnt_out(special[0]);
		_doprnt_out(special[1]);
		_doprnt_out(special[2]);
	}
	else
	{
		/* The digits again, rounded: after a carry out, the leading 1
		 * first. (Here, not in a procedure: the parts with 256 bytes
		 * of xdata have room for few frames.) */
		load();
		x = top - ((c | 0x20) == 'e' ? carry : 0);
		for (cnt = -carry; cnt < nint + nfrac - carry; cnt++)
		{
			if (cnt + carry == nint && point)
				_doprnt_out('.');
			if (cnt < 0)
				n = 1;
			else
			{
				n = digit(x - cnt);
				if (up && cnt >= last9)
					n = cnt == last9 ? n + 1 : 0;
			}
			_doprnt_out(n + '0');
		}
		if (point && !nfrac)
			_doprnt_out('.');
		if ((c | 0x20) == 'e')
		{
			_doprnt_out(c);
			_doprnt_out(top < 0 ? '-' : '+');
			if (top < 0)
				top = -top;
			_doprnt_out(top / 10 + '0');
			_doprnt_out(top % 10 + '0');
		}
	}
	if (flags & FL_LJUST)
		out_n(' ', pad);
}

#endif
