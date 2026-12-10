/*
 * doprnt.c - print formatted output, for the i51 platforms
 *
 * In place of core/printf/doprnt.c (lang/cem/libcc.ansi/build.py): the
 * same output as its formatter for every integer conversion, from about
 * half the code. Flags - + space # 0, a width and precision (also *), h
 * and l, and %d %i %u %o %x %X %p %b %c %s %n; any other character after
 * a % is put out as it is. %e %f %g %E %F %G go to _doprnt_flt(): the
 * conversions of i51/fltfmt.s, linked only into a program that
 * passes a floating value to a variadic function, else the stub of
 * core/printf/fltstub.c, which prints nothing.
 *
 * Written for the code generator of mach/i51: the counting and the error
 * state of the output in one procedure (out(), in assembly in
 * i51/doprnto.s), so that no call site tests a result; few locals, chars where they suffice; no switch (its
 * table would be data); one digit loop.
 */

#include <stdio.h>
#include <stdarg.h>
#include <limits.h>
#include "doprnt.h" /* core/printf */

#if ACKCONF_WANT_STDIO

int (*_doprnt_put)(int c);

/* Characters put; -1 after an output error, in idata. _doprnt_out(c)
 * puts c through _doprnt_put and counts it, also for fltfmt.s:
 * i51/doprnto.s, in assembly, as it is called for every character. */
extern int _doprnt_nr__idata;
#define nr _doprnt_nr__idata

#define out _doprnt_out

static void
out_n(int c, int n)
{
	while (--n >= 0)
		out(c);
}

static const char* fp; /* the format */

/* An integer's digits; for %e %f %g, _doprnt_flt()'s arguments (not on
 * the EM stack, of which the parts with 256 bytes of xdata have little)
 * and its number (doprnt.h). */
unsigned char _doprnt_buf[32];

/* A number in the format, of digits (0 if none). */
static int
gnum(void)
{
	int n = 0;
	unsigned char c;

	while ((c = *fp - '0') <= 9)
	{
		n = n * 10 + c;
		fp++;
	}
	return n;
}

int _vfprintf(const char* fmt, va_list ap)
{
	/* An item: pre[0..prefix) (a sign or 0x), zeroes zeroes, then
	 * s[0..len): digits made backwards from the end of buf, or a string.
	 * 32 binary digits are the most. */
	static char pre[2];
#define buf _doprnt_buf
	char* s;
	unsigned char c, i, flags, base, prefix;
	int width, zeroes, len;
	unsigned long val;

	nr = 0;
	fp = fmt;
		while ((c = *fp++) != 0)
	{
		if (c != '%')
		{
			out(c);
			continue;
		}

		flags = 0;
		for (;;)
		{
			c = *fp;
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
			fp++;
		}

		/* A negative width from '*' means '-'; a negative precision,
		 * none (-1). */
		if (*fp == '*')
		{
			fp++;
			width = va_arg(ap, int);
			if (width < 0)
			{
				width = -width;
				flags |= FL_LJUST;
			}
		}
		else
			width = gnum();
		zeroes = -1;
		if (*fp == '.')
		{
			if (*++fp == '*')
			{
				fp++;
				zeroes = va_arg(ap, int);
				if (zeroes < 0)
					zeroes = -1;
			}
			else
				zeroes = gnum();
		}
		if (flags & FL_LJUST)
			flags &= ~FL_ZEROFILL;

		c = *fp;
		if (c == 'l')
			flags |= FL_LONG;
		if (c == 'h' || c == 'l' || c == 'L')
			fp++;

		prefix = 0;
		s = (char*)buf + sizeof(buf);
		c = *fp++;
		if (c == 's')
		{
			s = va_arg(ap, char*);
			if (s == NULL)
				s = "(null)";
			for (len = 0; s[len] && len != zeroes; len++)
				;
			zeroes = 0;
		}
		else if (c == 'c')
		{
			*--s = va_arg(ap, int);
			len = 1;
			zeroes = 0;
		}
		else if (c == 'n')
		{
			if (flags & FL_LONG)
				*va_arg(ap, long*) = nr;
			else
				*va_arg(ap, int*) = nr;
			continue;
		}
		else if (c == 'e' || c == 'f' || c == 'g' || c == 'E' || c == 'F'
		    || c == 'G')
		{
			/* fltfmt.s or fltstub.c, which put through out() */
			_doprnt_fa.v = va_arg(ap, double);
			_doprnt_fa.c = c;
			_doprnt_fa.flags = flags;
			_doprnt_fa.width = width;
			_doprnt_fa.precision = zeroes;
			_doprnt_flt();
			continue;
		}
		else if (c == 'd' || c == 'i' || c == 'u' || c == 'o' || c == 'x'
		    || c == 'X' || c == 'p' || c == 'b')
		{
			/* A precision turns zero fill off, except for %p. */
			if (zeroes < 0)
				zeroes = 1;
			else if (c != 'p')
				flags &= ~FL_ZEROFILL;
			/* %p is an int (_EM_PSIZE == _EM_WSIZE); h is an int too
			 * (_EM_SSIZE == _EM_WSIZE). A signed value is
			 * sign-extended: negative as a long. */
			if (c == 'i')
				c = 'd';
			if (flags & FL_LONG)
				val = va_arg(ap, unsigned long);
			else if (c == 'd')
				val = va_arg(ap, int);
			else
				val = va_arg(ap, unsigned int);

			base = 10;
			if (c == 'o')
				base = 8;
			else if (c == 'b')
				base = 2;
			else if (c == 'x' || c == 'X' || c == 'p')
				base = 16;
			if (c == 'd')
			{
				if ((long)val < 0)
				{
					pre[prefix++] = '-';
					val = -val;
				}
				else if (flags & FL_SIGN)
					pre[prefix++] = '+';
				else if (flags & FL_SPACE)
					pre[prefix++] = ' ';
			}
			else if (base == 16 && val && (c == 'p' || (flags & FL_ALT)))
			{
				pre[0] = '0';
				pre[1] = c == 'p' ? 'x' : c;
				prefix = 2;
			}

			/* No digits for 0 with precision 0 */
			if (val || zeroes)
				do
				{
					i = (unsigned char)(val % base) + '0';
					if (i > '9')
						i += (c == 'X' ? 'A' : 'a') - '9' - 1;
					*--s = i;
					val /= base;
				} while (val);
			/* The alternate octal form starts with a 0 digit. */
			if ((flags & FL_ALT) && base == 8
			    && (s == (char*)buf + sizeof(buf) || *s != '0'))
				*--s = '0';

			len = (char*)buf + sizeof(buf) - s;
			zeroes -= len;
			if (zeroes < 0)
				zeroes = 0;
			if (zeroes > INT_MAX - len - prefix)
				return -1;
		}
		else
		{
			if (c == 0) /* '%' ends the format */
				break;
			out(c);
			continue;
		}

		/* Now width - the item is the fill: spaces before it, zeroes
		 * after its sign or 0x, or spaces after it (left-justified). */
		len += prefix;
		width = width > len + zeroes ? width - len - zeroes : 0;
		if (flags & FL_ZEROFILL)
		{
			zeroes += width;
			width = 0;
		}
		if (!(flags & FL_LJUST))
		{
			out_n(' ', width);
			width = 0;
		}
		for (i = 0; i < prefix; i++)
			out(pre[i]);
		out_n('0', zeroes);
		for (len -= prefix; --len >= 0;)
			out(*s++);
		out_n(' ', width);
	}
	return nr;
}

#endif
