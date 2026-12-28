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

#if _EM_PSIZE == 8
#include <stdint.h>
/* Start with %zu on wide models; other z conversions are not enabled. */
#define FL_SIZE 0x4000
/* size_t and uintptr_t use the same unsigned type in both wide models. */
#define WIDE_ARG(ap, c) ((c) == 'p' ? (uintptr_t)va_arg(ap, void*) : va_arg(ap, size_t))
#endif

/* The buffer holds the exact number. Additional precision and width
 * are streamed so they do not increase its size.
 */
#if ACKCONF_WANT_STDIO_FLOAT
#define BUFSIZE PRINTF_FLOAT_BUFSIZE
#elif _EM_LLSIZE == 8 && ACKCONF_WANT_STDIO_LONG_LONG
#define BUFSIZE (64 + 2)
#else
#define BUFSIZE (8 * _EM_LSIZE + 2)
#endif

/* Without float conversions, the formatter at the end of this file is
 * used: the same output from less code and stack. */
#define LEAN (!ACKCONF_WANT_STDIO_FLOAT)

int (*_doprnt_put)(int c);

/* A file that passes a floating value to a variadic function refers to
 * _doprnt_flt (cem's -F), and one that passes a long long to _doprnt_ll.
 * This links the formatter for it from libfp.a, which has, in this order:
 * this file with float conversions and long long; llref.c, which defines
 * _doprnt_ll and refers to _doprnt_any; and doprntll.c, this file with only
 * long long, which is linked if the first one was not. */
#ifdef FLOAT_LIBRARY
#if ACKCONF_WANT_STDIO_FLOAT
void _doprnt_flt(void)
{
}
#endif

void _doprnt_any(void)
{
}
#endif

/* n times c, and n characters from s; nonzero if output failed. */
static int
put_n(int c, int n)
{
	while (--n >= 0)
		if (_doprnt_put(c))
			return 1;
	return 0;
}

static int
put_s(const char* s, int n)
{
	while (--n >= 0)
		if (_doprnt_put(*s++))
			return 1;
	return 0;
}

#if !LEAN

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
			if (i > INT_MAX / 10 || (i == INT_MAX / 10 && c > INT_MAX % 10))
				return NULL;
			i = i * 10 + c;
			f++;
		}
		*ip = i;
	}
	return f;
}

#if _EM_PSIZE == 8 || _EM_WSIZE == _EM_PSIZE
#define set_pointer(flags) /* nothing */
#elif _EM_LSIZE == _EM_PSIZE
#define set_pointer(flags) (flags |= FL_LONG)
#else
#error garbage pointer size
#define set_pointer(flags) /* compilation might continue */
#endif

#define PUTC(c)                  \
	do                           \
	{                            \
	    if (_doprnt_put(c))      \
		    return -1;           \
	} while (0)

/* The base of an integer conversion. */
#define BASE(c) ((c) == 'o' ? 8 : (c) == 'b' ? 2 \
	: ((c) == 'x' || (c) == 'X' || (c) == 'p') ? 16 : 10)

/* What precedes the digits of a nonzero value: "0x"/"0X" (alternate form
 * of x and X, and always p) or the alternate octal '0'. The digits of a
 * nonzero value never start with '0', so that '0' is always needed.
 * Returns the new end of the buffer. */
static char*
o_prefix(int flags, char* s, char c)
{
	if (((flags & FL_ALT) && (c == 'x' || c == 'X')) || c == 'p')
	{
		*s++ = '0';
		*s++ = (c == 'X' ? 'X' : 'x');
	}
	else if ((flags & FL_ALT) && c == 'o')
		*s++ = '0';
	return s;
}

/* Upper case for %X: the digits a..f (and nothing else in s..e is a
 * lower-case letter). */
static void
o_upper(char* s, char* e)
{
	for (; s != e; s++)
		if (*s >= 'a')
			*s -= 'a' - 'A';
}

/* print an ordinal number */
static char*
o_print(va_list* ap, int flags, char* s, char c, int precision, int is_signed)
{
	unsigned long val;
	char* start;

/* The wide-pointer ABI also needs the 64-bit digit helper for %p and %zu. */
#if _EM_LLSIZE == 8 && (ACKCONF_WANT_STDIO_LONG_LONG || (_EM_PSIZE == 8 && _EM_LSIZE != 8))
	if (flags & FL_LONGLONG
#if _EM_PSIZE == 8 && _EM_LSIZE != 8
	    || c == 'p' || (flags & FL_SIZE)
#endif
	   )
	{
		unsigned long long ull;

#if _EM_PSIZE == 8 && _EM_LSIZE != 8
		if (c == 'p' || (flags & FL_SIZE))
			ull = WIDE_ARG(*ap, c);
		else
#endif
			ull = va_arg(*ap, unsigned long long);
		if (is_signed)
		{
			if ((long long)ull < 0)
			{
				*s++ = '-';
				ull = -ull;
			}
			else if (flags & FL_SIGN)
				*s++ = '+';
			else if (flags & FL_SPACE)
				*s++ = ' ';
		}

		if (!ull)
		{
			if (!precision)
			{
				if ((flags & FL_ALT) && c == 'o')
					*s++ = '0';
				return s;
			}
		}
		else
			s = o_prefix(flags, s, c);

		start = s;
		s = _ll_compute(ull, BASE(c), s, precision);
		if (c == 'X')
			o_upper(start, s);
		return s;
	}
#endif

	/* Fetch any size as an unsigned long; a signed value sign-extended,
	 * so that it is negative as a long when it was negative. Both h and
	 * l (%hp, as set_pointer() makes it) mean an int. */
#if _EM_PSIZE == 8 && _EM_LSIZE == 8
	if (c == 'p' || (flags & FL_SIZE))
		val = WIDE_ARG(*ap, c);
	else
#endif
	if ((flags & (FL_SHORT | FL_LONG)) == FL_LONG)
		val = va_arg(*ap, unsigned long);
	else
	{
		val = va_arg(*ap, unsigned int);
		if (is_signed)
			val = (long)(int)val;
#if _EM_SSIZE < _EM_WSIZE
		if ((flags & (FL_SHORT | FL_LONG)) == FL_SHORT)
			val = is_signed ? (long)(short)val : (unsigned short)val;
#endif
	}

	if (is_signed)
	{
		if ((long)val < 0)
		{
			*s++ = '-';
			val = -val;
		}
		else if (flags & FL_SIGN)
			*s++ = '+';
		else if (flags & FL_SPACE)
			*s++ = ' ';
	}
	if (!val)
	{
		if (!precision)
		{
			if ((flags & FL_ALT) && c == 'o')
				*s++ = '0';
			return s;
		}
	}
	else
		s = o_prefix(flags, s, c);

	start = s;
	s = _i_compute(val, BASE(c), s, precision);
	if (c == 'X')
		o_upper(start, s);
	return s;
}

int _vfprintf(const char* fmt, va_list ap)
{
	char* s;
	int j;
	int i, c, width, precision, zfill, flags, between_fill;
	int integer, prefix, precision_zeroes, field_length;
	int nrchars = 0;
	char *s1;
#if ACKCONF_WANT_STDIO_FLOAT
	struct _printf_float_tail tail;
#endif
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
			if (nrchars == INT_MAX)
				return -1;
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

		/* gnum() gives 0 for an absent width; only '*' gives a negative
		 * one, which means '-' and its absolute value. */
		fmt = gnum(fmt, &width, &ap);
		if (!fmt || width == INT_MIN)
			return -1;
		if (*fmt == '.')
		{
			fmt = gnum(fmt + 1, &precision, &ap);
			if (!fmt)
				return -1;
			if (precision >= 0)
				flags |= FL_PRECSPEC;
		}

		if (width < 0)
		{
			width = -width;
			flags |= FL_LJUST;
		}

		if (flags & FL_SIGN)
			flags &= ~FL_SPACE;

		if (flags & FL_LJUST)
			flags &= ~FL_ZEROFILL;

		s = s1 = buf;
#if ACKCONF_WANT_STDIO_FLOAT
		tail.suffix = NULL;
		tail.zeroes = 0;
#endif
		integer = 0;
		precision_zeroes = 0;

		switch (*fmt)
		{
#if _EM_PSIZE == 8
			case 'z':
				if (fmt[1] == 'u')
				{
					flags |= FL_SIZE;
					fmt++;
				}
				break;
#endif
			case 'h':
				flags |= FL_SHORT;
				fmt++;
				break;
			case 'l':
#if _EM_LLSIZE == 8 && ACKCONF_WANT_STDIO_LONG_LONG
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
				if (nrchars == INT_MAX)
					return -1;
#ifdef CPM
				if (c == '\n')
				{
					if (nrchars == INT_MAX - 1)
						return -1;
					PUTC('\r');
					nrchars++;
				}
#endif
				PUTC(c);
				nrchars++;
				continue;
			case 'n':
#if _EM_SSIZE < _EM_WSIZE
				if (flags & FL_SHORT)
					*va_arg(ap, short*) = (short)nrchars;
				else
#endif
#if _EM_LLSIZE == 8 && ACKCONF_WANT_STDIO_LONG_LONG
				if (flags & FL_LONGLONG)
					*va_arg(ap, long long*) = (long long)nrchars;
				else
#endif
#if _EM_LSIZE > _EM_WSIZE
				if (flags & FL_LONG)
					*va_arg(ap, long*) = (long)nrchars;
				else
#endif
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
			case 'F':
			case 'f':
			case 'E':
			case 'e':
				if (!(flags & FL_PRECSPEC))
					precision = 6;

				flags |= FL_SIGNEDCONV;
				s = _f_print_decimal(&ap, &flags, s, c, precision, &tail);
				if (!s)
					return -1;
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
#if ACKCONF_WANT_STDIO_FLOAT
		if (tail.zeroes > INT_MAX - field_length)
			return -1;
		field_length += tail.zeroes;
#endif

		/* between_fill is true under the following conditions:
		 * 1- the fill character is '0'
		 * and
		 * 2a- the number is of the form 0x... or 0X...
		 * or
		 * 2b- the number contains a sign or space
		 */
		between_fill = (flags & FL_ZEROFILL) && prefix;

		/* Right-justified: the fill first, but zeroes after a sign or
		 * 0x; then the precision's zeroes, the rest, and spaces after
		 * a left-justified field. */
		if ((i = width - field_length) < 0)
			i = 0;
		if (field_length + i > INT_MAX - nrchars)
			return -1;
		nrchars += field_length + i;
		if (!(flags & FL_LJUST) && !between_fill)
		{
			if (put_n(zfill, i))
				return -1;
			i = 0;
		}
		if (put_s(s1, prefix))
			return -1;
		if (!(flags & FL_LJUST))
		{
			if (put_n(zfill, i))
				return -1;
			i = 0;
		}
#if ACKCONF_WANT_STDIO_FLOAT
		if (tail.suffix)
		{
			if (put_s(s1 + prefix, tail.suffix - (s1 + prefix)) ||
			    put_n('0', tail.zeroes) || put_s(tail.suffix, s - tail.suffix))
				return -1;
		}
		else
#endif
		if (put_n('0', precision_zeroes) || put_s(s1 + prefix, j - prefix))
			return -1;
		if (put_n(' ', i))
			return -1;
	}
	return nrchars;
}

#else /* LEAN */

/*
 * The formatter without float conversions, for small code and a small stack (the i51
 * platforms): one procedure whose locals have no address taken, so that
 * a code generator can keep them in registers; if-chains instead of
 * switches, whose case tables are data; digits made by a loop, not by
 * recursion. Its output is that of the formatter above.
 */

#if _EM_LLSIZE == 8 && ACKCONF_WANT_STDIO_LONG_LONG
#define LEAN_LL 1
typedef unsigned long long value_t;
typedef long long signed_value_t;
#else
#define LEAN_LL 0
typedef unsigned long value_t;
typedef long signed_value_t;
#endif

static int num; /* gnum()'s result */

/* A decimal number at f: its value in num; returns the end. */
static const char*
gnum(const char* f)
{
	int c;

	num = 0;
	while ((c = *f - '0') >= 0 && c <= 9)
	{
		if (num > INT_MAX / 10 || (num == INT_MAX / 10 && c > INT_MAX % 10))
			return NULL;
		num = num * 10 + c;
		f++;
	}
	return f;
}

int _vfprintf(const char* fmt, va_list ap)
{
	/* An item is buf[0..prefix) (a sign or 0x), precision zeroes, then
	 * s[0..j): digits made backwards from the end of buf, or a string. */
	static char buf[BUFSIZE];
	char* s;
	int c, flags, width, precision, prefix, j;
	int nrchars = 0;
	value_t val;

	while ((c = *fmt++) != 0)
	{
		if (c != '%')
		{
		literal:
			if (nrchars == INT_MAX || _doprnt_put(c))
				return -1;
			nrchars++;
			continue;
		}

		flags = 0;
		for (;;)
		{
			c = *fmt;
			if (c == '-')
				flags |= FL_LJUST;
			else if (c == '+')
				flags |= FL_SIGN;
			else if (c == ' ')
				flags |= FL_SPACE;
			else if (c == '#')
				flags |= FL_ALT;
			else if (c == '0')
				flags |= FL_ZEROFILL;
			else
				break;
			fmt++;
		}

		/* A negative width from '*' means '-'; a negative precision,
		 * none (-1). */
		if (*fmt == '*')
		{
			fmt++;
			width = va_arg(ap, int);
			if (width == INT_MIN)
				return -1;
			if (width < 0)
			{
				width = -width;
				flags |= FL_LJUST;
			}
		}
		else
		{
			fmt = gnum(fmt);
			if (!fmt)
				return -1;
			width = num;
		}
		precision = -1;
		if (*fmt == '.')
		{
			if (*++fmt == '*')
			{
				fmt++;
				precision = va_arg(ap, int);
				if (precision < 0)
					precision = -1;
			}
			else
			{
				fmt = gnum(fmt);
				if (!fmt)
					return -1;
				precision = num;
			}
		}
		if (flags & FL_LJUST)
			flags &= ~FL_ZEROFILL;

		c = *fmt;
		if (c == 'h')
			flags |= FL_SHORT;
		else if (c == 'l')
			flags |= FL_LONG;
#if LEAN_LL
		if (c == 'l' && fmt[1] == 'l')
		{
			flags ^= FL_LONG | FL_LONGLONG;
			fmt++;
		}
#endif
		if (c == 'h' || c == 'l' || c == 'L')
			fmt++;
#if _EM_PSIZE == 8
		else if (c == 'z' && fmt[1] == 'u')
		{
			flags |= FL_SIZE;
			fmt++;
		}
#endif

		prefix = 0;
		s = buf + BUFSIZE;
		c = *fmt++;
		if (c == 's')
		{
			s = va_arg(ap, char*);
			if (s == NULL)
				s = "(null)";
			for (j = 0; j != precision && s[j]; j++)
				if (j == INT_MAX)
					return -1;
			precision = 0;
		}
		else if (c == 'c')
		{
			*--s = va_arg(ap, int);
			j = 1;
			precision = 0;
		}
		else if (c == 'n')
		{
#if _EM_SSIZE < _EM_WSIZE
			if (flags & FL_SHORT)
				*va_arg(ap, short*) = nrchars;
			else
#endif
#if LEAN_LL
			if (flags & FL_LONGLONG)
				*va_arg(ap, long long*) = nrchars;
			else
#endif
#if _EM_LSIZE > _EM_WSIZE
			if (flags & FL_LONG)
				*va_arg(ap, long*) = nrchars;
			else
#endif
				*va_arg(ap, int*) = nrchars;
			continue;
		}
		else if (c == 'd' || c == 'i' || c == 'u' || c == 'o' || c == 'x'
		    || c == 'X' || c == 'p' || c == 'b')
		{
			if (c == 'i')
				c = 'd';
			/* A precision turns zero fill off, except for %p. */
			if (precision < 0)
				precision = 1;
			else if (c != 'p')
				flags &= ~FL_ZEROFILL;
#if _EM_PSIZE != _EM_WSIZE && _EM_PSIZE != 8
			/* a pointer is a long (set_pointer above); %hp an int */
			if (c == 'p')
			{
				if (flags & FL_SHORT)
					flags &= ~FL_SHORT;
				else
					flags |= FL_LONG;
			}
#endif
			/* a signed value is sign-extended: negative as a value_t */
#if _EM_PSIZE == 8
			if (c == 'p' || (flags & FL_SIZE))
				val = WIDE_ARG(ap, c);
			else
#endif
#if LEAN_LL
			if (flags & FL_LONGLONG)
				val = va_arg(ap, unsigned long long);
			else if ((flags & FL_LONG) && c == 'd')
				val = va_arg(ap, long);
			else
#endif
			if (flags & FL_LONG)
				val = va_arg(ap, unsigned long);
			else if (c == 'd')
				val = va_arg(ap, int);
			else
				val = va_arg(ap, unsigned int);
#if _EM_SSIZE < _EM_WSIZE
			if (flags & FL_SHORT)
			{
				if (c == 'd')
					val = (short)val;
				else
					val = (unsigned short)val;
			}
#endif

			j = 10;
			if (c == 'd')
			{
				if ((signed_value_t)val < 0)
				{
					buf[prefix++] = '-';
					val = -val;
				}
				else if (flags & FL_SIGN)
					buf[prefix++] = '+';
				else if (flags & FL_SPACE)
					buf[prefix++] = ' ';
			}
			else if (c == 'o')
				j = 8;
			else if (c == 'b')
				j = 2;
			else if (c != 'u')
			{
				j = 16;
				if (val && (c == 'p' || (flags & FL_ALT)))
				{
					buf[0] = '0';
					buf[1] = c;
					if (c == 'p')
						buf[1] = 'x';
					prefix = 2;
				}
			}

			/* No digits for 0 with precision 0 */
			if (val || precision)
				do
				{
					*--s = val % j + '0';
					if (*s > '9')
					{
						*s += 'a' - '9' - 1;
						if (c == 'X')
							*s -= 'a' - 'A';
					}
					val /= j;
				} while (val);
			/* The alternate octal form starts with a 0 digit. */
			if ((flags & FL_ALT) && c == 'o'
			    && (s == buf + BUFSIZE || *s != '0'))
				*--s = '0';

			j = buf + BUFSIZE - s;
			precision -= j;
			if (precision < 0)
				precision = 0;
			if (precision > INT_MAX - j - prefix)
				return -1;
		}
		else
		{
			if (c == 0) /* '%' ends the format */
				break;
			goto literal;
		}

		/* Now width - the item is the fill: spaces before it, zeroes
		 * after its sign or 0x, or spaces after it (left-justified). */
		c = prefix + precision + j;
		width = width > c ? width - c : 0;
		if (c + width > INT_MAX - nrchars)
			return -1;
		nrchars += c + width;
		if (flags & FL_ZEROFILL)
		{
			precision += width;
			width = 0;
		}
		if (!(flags & FL_LJUST))
		{
			if (put_n(' ', width))
				return -1;
			width = 0;
		}
		if (put_s(buf, prefix) || put_n('0', precision) || put_s(s, j)
		    || put_n(' ', width))
			return -1;
	}
	return nrchars;
}

#endif /* LEAN */

#endif
