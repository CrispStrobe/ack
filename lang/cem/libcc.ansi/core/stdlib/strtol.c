/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */

#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <stdlib.h>

static int digit_value(unsigned char c)
{
	if (c >= '0' && c <= '9')
		return c - '0';
	if (c >= 'A' && c <= 'Z')
		return c - 'A' + 10;
	if (c >= 'a' && c <= 'z')
		return c - 'a' + 10;
	return -1;
}

static unsigned long
string2long(const char* nptr, char** endptr,
    int base, int is_signed);

long int
strtol(const char* nptr, char** endptr, int base)
{
	return (signed long)string2long(nptr, endptr, base, 1);
}

unsigned long int
strtoul(const char* nptr, char** endptr, int base)
{
	return (unsigned long)string2long(nptr, endptr, base, 0);
}

#if _EM_LLSIZE == 8
static unsigned long long
string2ll(const char* nptr, char** endptr, int base, int is_signed);

long long
strtoll(const char* nptr, char** endptr, int base)
{
	return (long long)string2ll(nptr, endptr, base, 1);
}

unsigned long long
strtoull(const char* nptr, char** endptr, int base)
{
	return string2ll(nptr, endptr, base, 0);
}

static unsigned long long
string2ll(const char* nptr, char** const endptr, int base, int is_signed)
{
	int v;
	unsigned long long val = 0;
	int c;
	int ovfl = 0, sign = 1;
	const char *startnptr = nptr, *nrstart;

	if (endptr)
		*endptr = (char*)nptr;
	if (base != 0 && (base < 2 || base > 36))
	{
		errno = EINVAL;
		return 0;
	}
	while (isspace((unsigned char)*nptr))
		nptr++;
	c = *nptr;

	if (c == '-' || c == '+')
	{
		if (c == '-')
			sign = -1;
		nptr++;
	}
	/* Without a following hex digit, only the initial zero is part of
	 * the subject sequence (e.g. "0x" must leave endptr at the x). */
	if ((base == 0 || base == 16) && nptr[0] == '0'
	    && (nptr[1] == 'x' || nptr[1] == 'X')
	    && (v = digit_value((unsigned char)nptr[2])) >= 0 && v < 16)
	{
		base = 16;
		nptr += 2;
	}
	else if (base == 0)
		base = *nptr == '0' ? 8 : 10;
	nrstart = nptr;

	while ((v = digit_value((unsigned char)*nptr)) >= 0 && v < base)
	{
		if (!ovfl)
		{
			if (val > (ULLONG_MAX - v) / base)
				++ovfl;
			else
				val = (val * base) + v;
		}
		nptr++;
	}
	if (endptr)
	{
		if (nrstart == nptr)
			*endptr = (char*)startnptr;
		else
			*endptr = (char*)nptr;
	}

	if (!ovfl && is_signed)
	{
		if (sign < 0 && val > -(LLONG_MIN + 1) + 1ULL)
			ovfl++;
		else if (sign > 0 && val > LLONG_MAX)
			ovfl++;
	}

	if (ovfl)
	{
		errno = ERANGE;
		if (is_signed)
			return sign < 0 ? LLONG_MIN : LLONG_MAX;
		return ULLONG_MAX;
	}
	return sign < 0 ? -val : val;
}
#endif

static unsigned long
string2long(const char* nptr, char** const endptr,
    int base, int is_signed)
{
	int v;
	unsigned long val = 0;
	int c;
	int ovfl = 0, sign = 1;
	const char *startnptr = nptr, *nrstart;

	if (endptr)
		*endptr = (char*)nptr;
	if (base != 0 && (base < 2 || base > 36))
	{
		errno = EINVAL;
		return 0;
	}
	while (isspace((unsigned char)*nptr))
		nptr++;
	c = *nptr;

	if (c == '-' || c == '+')
	{
		if (c == '-')
			sign = -1;
		nptr++;
	}
	if ((base == 0 || base == 16) && nptr[0] == '0'
	    && (nptr[1] == 'x' || nptr[1] == 'X')
	    && (v = digit_value((unsigned char)nptr[2])) >= 0 && v < 16)
	{
		base = 16;
		nptr += 2;
	}
	else if (base == 0)
		base = *nptr == '0' ? 8 : 10;
	nrstart = nptr;

	while ((v = digit_value((unsigned char)*nptr)) >= 0 && v < base)
	{
		if (!ovfl)
		{
			if (val > (ULONG_MAX - v) / base)
				++ovfl;
			else
				val = (val * base) + v;
		}
		nptr++;
	}
	if (endptr)
	{
		if (nrstart == nptr)
			*endptr = (char*)startnptr;
		else
			*endptr = (char*)nptr;
	}

	if (!ovfl)
	{
		/* Overflow is only possible when converting a signed long.
		 * The "-(LONG_MIN+1)+(unsigned long) 1" construction is there
		 * to prevent overflow warnings on -LONG_MIN.
		 */
		if (is_signed
		    && ((sign < 0 && val > -(LONG_MIN + 1) + (unsigned long)1)
		           || (sign > 0 && val > LONG_MAX)))
			ovfl++;
	}

	if (ovfl)
	{
		errno = ERANGE;
		if (is_signed)
			if (sign < 0)
				return LONG_MIN;
			else
				return LONG_MAX;
		else
			return ULONG_MAX;
	}
	return (sign * val);
}
