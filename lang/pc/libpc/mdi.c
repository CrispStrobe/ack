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

/* Author: J.W. Stevenson */

#include "pc.h"
#include <em_abs.h>
#include <limits.h>

int _mdi(int j, int i)
{

	if (j <= 0)
		_trp(EMOD);
	i = i % j;
	if (i < 0)
		i += j;
	return (i);
}

long _mdil(long j, long i)
{

	if (j <= 0)
		_trp(EMOD);
	i = i % j;
	if (i < 0)
		i += j;
	return (i);
}

int _dvi(unsigned int j, unsigned int i)
{
	int neg = 0;

	if (j == 0)
	{
		_trp(EIDIVZ);
		return 0;
	}
	/* The caller passes signed operands as bit patterns.  Conversion to a
	 * signed type can trap in EM, even when only testing the sign. */
	if (j > INT_MAX)
	{
		j = 0U - j;
		neg = 1;
	}
	if (i > INT_MAX)
	{
		i = 0U - i;
		neg = !neg;
	}
	i = i / j;
	if (i > INT_MAX)
	{
		/* Only MIN / 1 and MIN / -1 can have this magnitude.  Keep the
		 * representable negative result; trap the positive overflow. */
		if (!neg)
			_trp(EIOVFL);
		return INT_MIN;
	}
	if (neg)
		return -(int)i;
	return (int)i;
}

long _dvil(unsigned long j, unsigned long i)
{
	int neg = 0;

	if (j == 0)
	{
		_trp(EIDIVZ);
		return 0L;
	}
	if (j > LONG_MAX)
	{
		j = 0UL - j;
		neg = 1;
	}
	if (i > LONG_MAX)
	{
		i = 0UL - i;
		neg = !neg;
	}
	i = i / j;
	if (i > LONG_MAX)
	{
		if (!neg)
			_trp(EIOVFL);
		return LONG_MIN;
	}
	if (neg)
		return -(long)i;
	return (long)i;
}
