/*
 * doprnt.c - print formatted output
 */
/* $Id$ */

#include <ctype.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
#include <limits.h>
#include "doprnt.h"

#if ACKCONF_WANT_STDIO

/*
 * Numbers are rendered in buf: room for %f of the largest long double
 * (its digits, a sign, the point) with MAXPREC digits after the point.
 * Floating precision is limited to MAXPREC. Integer precision zeroes are
 * streamed separately, so their count does not increase this buffer.
 */
#define MAXPREC 128
#if ACKCONF_WANT_STDIO_FLOAT
#include <float.h>
#define BUFSIZE (LDBL_MAX_10_EXP + 4 + MAXPREC)
#else
#define BUFSIZE (MAXPREC + 8)
#endif

/* gnum() is used to get the width and precision fields of a format. */
static const char*
gnum(const char* f, int* ip, va_list* app)
{
	int i, c;

	if (*f == '*')
	{
		*ip = va_arg((*app), int);
		f++;
	}
	else
	{
		i = 0;
		while ((c = *f - '0') >= 0 && c <= 9)
		{
			i = i * 10 + c;
			f++;
		}
		*ip = i;
	}
	return f;
}

#if _EM_WSIZE == _EM_PSIZE
#define set_pointer(flags) /* nothing */
#elif _EM_LSIZE == _EM_PSIZE
#define set_pointer(flags) (flags |= FL_LONG)
#else
#error garbage pointer size
#define set_pointer(flags) /* compilation might continue */
#endif

int (*_doprnt_put)(int c);

#define PUTC(c)                  \
	do                           \
	{                            \
	    if (_doprnt_put(c))      \
		    return -1;           \
	} while (0)

/* print an ordinal number */
static char*
o_print(va_list* ap, int flags, char* s, char c, int precision, int is_signed)
{
	long signed_val;
	unsigned long unsigned_val;
	char* old_s = s;
	int base;

#if _EM_LLSIZE == 8
	if (flags & FL_LONGLONG)
	{
		unsigned long long ull;
		long long sll;
		char* start;

		if (is_signed)
		{
			sll = va_arg(*ap, long long);
			if (sll < 0)
			{
				*s++ = '-';
				ull = -(unsigned long long)sll;
			}
			else
			{
				if (flags & FL_SIGN)
					*s++ = '+';
				else if (flags & FL_SPACE)
					*s++ = ' ';
				ull = (unsigned long long)sll;
			}
		}
		else
			ull = va_arg(*ap, unsigned long long);

		if (!ull)
		{
			if (!precision)
			{
				if ((flags & FL_ALT) && c == 'o')
					*s++ = '0';
				return s;
			}
		}
		else if (((flags & FL_ALT) && (c == 'x' || c == 'X')) || c == 'p')
		{
			*s++ = '0';
			*s++ = (c == 'X' ? 'X' : 'x');
		}

		switch (c)
		{
			case 'b':
				base = 2;
				break;
			case 'o':
				base = 8;
				break;
			case 'd':
			case 'i':
			case 'u':
				base = 10;
				break;
			case 'x':
			case 'X':
			case 'p':
				base = 16;
				break;
		}

		start = s;
		s = _ll_compute(ull, base, s, precision);
		/* Octal's alternate form ensures a leading zero, including that
		 * supplied by the precision; it is not an independent prefix. */
		if ((flags & FL_ALT) && c == 'o' && *start != '0')
		{
			memmove(start + 1, start, s - start);
			*start = '0';
			s++;
		}
		if (c == 'X')
			while (start != s)
			{
				*start = toupper(*start);
				start++;
			}
		return s;
	}
#endif

	switch (flags & (FL_SHORT | FL_LONG))
	{
		case FL_SHORT:
			if (is_signed)
			{
				signed_val = (short)va_arg(*ap, int);
			}
			else
			{
				unsigned_val = (unsigned short)va_arg(*ap, unsigned);
			}
			break;
		case FL_LONG:
			if (is_signed)
			{
				signed_val = va_arg(*ap, long);
			}
			else
			{
				unsigned_val = va_arg(*ap, unsigned long);
			}
			break;
		default:
			if (is_signed)
			{
				signed_val = va_arg(*ap, int);
			}
			else
			{
				unsigned_val = va_arg(*ap, unsigned int);
			}
			break;
	}

	if (is_signed)
	{
		if (signed_val < 0)
		{
			*s++ = '-';
			unsigned_val = -(unsigned long)signed_val;
		}
		else
		{
			if (flags & FL_SIGN)
				*s++ = '+';
			else if (flags & FL_SPACE)
				*s++ = ' ';
			unsigned_val = signed_val;
		}
	}
	if (!unsigned_val)
	{
		if (!precision)
		{
			if ((flags & FL_ALT) && c == 'o')
				*s++ = '0';
			return s;
		}
	}
	else if (((flags & FL_ALT) && (c == 'x' || c == 'X'))
	    || c == 'p')
	{
		*s++ = '0';
		*s++ = (c == 'X' ? 'X' : 'x');
	}

	switch (c)
	{
		case 'b':
			base = 2;
			break;
		case 'o':
			base = 8;
			break;
		case 'd':
		case 'i':
		case 'u':
			base = 10;
			break;
		case 'x':
		case 'X':
		case 'p':
			base = 16;
			break;
	}

	s = _i_compute(unsigned_val, base, s, precision);
	if ((flags & FL_ALT) && c == 'o' && *old_s != '0')
	{
		memmove(old_s + 1, old_s, s - old_s);
		*old_s = '0';
		s++;
	}

	if (c == 'X')
		while (old_s != s)
		{
			*old_s = toupper(*old_s);
			old_s++;
		}

	return s;
}

int _vfprintf(const char* fmt, va_list ap)
{
	char* s;
	int j;
	int i, c, width, precision, zfill, flags, between_fill;
	int integer, prefix, precision_zeroes, field_length;
	int nrchars = 0;
	const char* oldfmt;
	char *s1;
	static char buf[BUFSIZE]; /* used to store rendered numbers */

	while (c = *fmt++)
	{
		if (c != '%')
		{
#ifdef CPM
			if (c == '\n')
			{
				PUTC('\r');
			}
#endif
			PUTC(c);
			nrchars++;
			continue;
		}
		flags = 0;
		do
		{
			switch (*fmt)
			{
				case '-':
					flags |= FL_LJUST;
					break;
				case '+':
					flags |= FL_SIGN;
					break;
				case ' ':
					flags |= FL_SPACE;
					break;
				case '#':
					flags |= FL_ALT;
					break;
				case '0':
					flags |= FL_ZEROFILL;
					break;
				default:
					flags |= FL_NOMORE;
					continue;
			}
			fmt++;
		} while (!(flags & FL_NOMORE));

		oldfmt = fmt;
		fmt = gnum(fmt, &width, &ap);
		if (fmt != oldfmt)
			flags |= FL_WIDTHSPEC;

		if (*fmt == '.')
		{
			fmt++;
			oldfmt = fmt;
			fmt = gnum(fmt, &precision, &ap);
			if (precision >= 0)
				flags |= FL_PRECSPEC;
		}

		if ((flags & FL_WIDTHSPEC) && width < 0)
		{
			width = -width;
			flags |= FL_LJUST;
		}
		if (!(flags & FL_WIDTHSPEC))
			width = 0;

		if (flags & FL_SIGN)
			flags &= ~FL_SPACE;

		if (flags & FL_LJUST)
			flags &= ~FL_ZEROFILL;

		s = s1 = buf;
		integer = 0;
		precision_zeroes = 0;

		switch (*fmt)
		{
			case 'h':
				flags |= FL_SHORT;
				fmt++;
				break;
			case 'l':
#if _EM_LLSIZE == 8
				if (fmt[1] == 'l')
				{
					flags |= FL_LONGLONG;
					fmt += 2;
				}
				else
#endif
				{
					flags |= FL_LONG;
					fmt++;
				}
				break;
			case 'L':
				flags |= FL_LONGDOUBLE;
				fmt++;
				break;
		}

		switch (c = *fmt++)
		{
			default:
#ifdef CPM
				if (c == '\n')
				{
					PUTC('\r');
					nrchars++;
				}
#endif
				PUTC(c);
				nrchars++;
				continue;
			case 'n':
				if (flags & FL_SHORT)
					*va_arg(ap, short*) = (short)nrchars;
#if _EM_LLSIZE == 8
				else if (flags & FL_LONGLONG)
					*va_arg(ap, long long*) = (long long)nrchars;
#endif
				else if (flags & FL_LONG)
					*va_arg(ap, long*) = (long)nrchars;
				else
					*va_arg(ap, int*) = (int)nrchars;
				continue;
			case 's':
				s1 = va_arg(ap, char*);
				if (s1 == NULL)
					s1 = "(null)";
				s = s1;
				while (!(flags & FL_PRECSPEC) || precision)
				{
					if (*s == '\0')
						break;
					s++;
					if (flags & FL_PRECSPEC)
						precision--;
				}
				break;
			case 'p':
				set_pointer(flags);
			/* fallthrough */
			case 'b':
			case 'o':
			case 'u':
			case 'x':
			case 'X':
				if (!(flags & FL_PRECSPEC))
					precision = 1;
				else if (c != 'p')
					flags &= ~FL_ZEROFILL;
				integer = 1;
				s = o_print(&ap, flags, s, c, precision != 0, 0);
				break;
			case 'd':
			case 'i':
				flags |= FL_SIGNEDCONV;
				if (!(flags & FL_PRECSPEC))
					precision = 1;
				else
					flags &= ~FL_ZEROFILL;
				integer = 1;
				s = o_print(&ap, flags, s, c, precision != 0, 1);
				break;
			case 'c':
				*s++ = va_arg(ap, int);
				break;
#if ACKCONF_WANT_STDIO_FLOAT
			case 'G':
			case 'g':
				if ((flags & FL_PRECSPEC) && (precision == 0))
					precision = 1;
			case 'f':
			case 'E':
			case 'e':
				if (!(flags & FL_PRECSPEC))
					precision = 6;

				if (precision > MAXPREC)
					precision = MAXPREC;

				flags |= FL_SIGNEDCONV;
				s = _f_print(&ap, flags, s, c, precision);
				break;
#endif
			case 'r':
				ap = va_arg(ap, va_list);
				fmt = va_arg(ap, char*);
				continue;
		}
		zfill = ' ';
		if (flags & FL_ZEROFILL)
			zfill = '0';
		j = s - s1;
		prefix = 0;
		if ((flags & FL_SIGNEDCONV) && j > 0
		    && (*s1 == '+' || *s1 == '-' || *s1 == ' '))
			prefix = 1;
		else if ((c == 'x' || c == 'X' || c == 'p') && j >= 2
		         && s1[0] == '0' && (s1[1] == 'x' || s1[1] == 'X'))
			prefix = 2;

		/* Precision counts digits, excluding a sign or hexadecimal prefix.
		 * The alternate-octal zero is a digit and already contributes to j.
		 * Render only the value above, then stream any additional zeroes.
		 */
		if (integer && precision > j - prefix)
			precision_zeroes = precision - (j - prefix);
		if (precision_zeroes > INT_MAX - j)
			return -1;
		field_length = j + precision_zeroes;

		/* between_fill is true under the following conditions:
		 * 1- the fill character is '0'
		 * and
		 * 2a- the number is of the form 0x... or 0X...
		 * or
		 * 2b- the number contains a sign or space
		 */
		between_fill = (flags & FL_ZEROFILL) && prefix;

		if ((i = width - field_length) > 0)
			if (!(flags & FL_LJUST))
			{ /* right justify */
				nrchars += i;
				if (between_fill)
				{
					j -= prefix;
					nrchars += prefix;
					while (prefix--)
						PUTC(*s1++);
					prefix = 0;
				}
				do
				{
					PUTC(zfill);
				} while (--i);
			}

		if (precision_zeroes)
		{
			j -= prefix;
			nrchars += prefix + precision_zeroes;
			while (prefix--)
				PUTC(*s1++);
			while (precision_zeroes--)
				PUTC('0');
		}

		nrchars += j;
		while (--j >= 0)
		{
			PUTC(*s1++);
		}

		if (i > 0)
			nrchars += i;
		while (--i >= 0)
			PUTC(zfill);
	}
	return nrchars;
}

#endif
