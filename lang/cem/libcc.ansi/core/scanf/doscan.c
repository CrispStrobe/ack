/*
 * doscan.c - scan formatted input
 */
/* $Id$ */

#include <stdio.h>
#include <stdlib.h>
#include <ctype.h>
#include <stdarg.h>
#include <limits.h>
#include "doscan.h"

#if ACKCONF_WANT_STDIO

#if _EM_WSIZE == _EM_PSIZE
#define set_pointer(flags) /* nothing */
#elif _EM_LSIZE == _EM_PSIZE
#define set_pointer(flags) (flags |= FL_LONG)
#else
#error garbage pointer size
#define set_pointer(flags) /* compilation might continue */
#endif

#define NR_CHARS 256

static char Xtable[NR_CHARS];

/* Counts must also cover long fields on targets with a 16-bit int. */
#if _EM_LLSIZE == 8 && ACKCONF_WANT_STDIO_LONG_LONG
typedef unsigned long long scan_count_t;
#else
typedef unsigned long scan_count_t;
#endif

/* After this many significant digits even a binary integer overflows the
 * widest conversion type. Later digits still belong to the input field, but
 * cannot change the conversion result. Allow a sign and a terminator too. */
#define INT_DIGITS (sizeof(scan_count_t) * CHAR_BIT + 1)
static char int_buf[INT_DIGITS + 2];

#if ACKCONF_WANT_STDIO_FLOAT
#ifdef ACK_DARWIN_DECIMAL_SCAN
#define DECIMAL_FIELD_LIMIT 512
static char inp_buf[DECIMAL_FIELD_LIMIT + 1];
#else
#include "../stdlib/ext_fmt.h"
#endif
#endif

int (*_doscan_get)(void);
void (*_doscan_unget)(int c);

/* Consume the current integer-field character. An exhausted explicit width
 * acts like EOF without reading (or subsequently pushing back) another byte.
 */
static int o_next(scan_count_t* width, int limited, scan_count_t* count)
{
	++*count;
	if (limited && --*width == 0)
		return EOF;
	return _doscan_get();
}

/* Consume the whole integer input item, storing only a bounded equivalent
 * spelling. Leading zeroes are discarded after base selection. Keeping
 * INT_DIGITS significant digits preserves both exact values and overflow;
 * the existing strto* routines remain responsible for signed/range handling.
 * The resolved base is explicit because removing zeroes would otherwise
 * change an octal %i field into decimal. Return whether the item is complete.
 */
static int o_collect(int c, char type, scan_count_t width, int limited,
    int* basep, scan_count_t* count)
{
	char* bufp = int_buf;
	int base;
	int digit_seen = 0;
	int significant = 0;
	int digit;

	*count = 0;

	switch (type)
	{
		case 'i': /* i means octal, decimal or hexadecimal */
		case 'p':
		case 'x':
		case 'X':
			base = 16;
			break;
		case 'd':
		case 'u':
			base = 10;
			break;
		case 'o':
			base = 8;
			break;
		case 'b':
			base = 2;
			break;
	}

	if (c == '-' || c == '+')
	{
		*bufp++ = c;
		c = o_next(&width, limited, count);
	}

	if (c == '0' && base == 16)
	{
		digit_seen = 1;
		c = o_next(&width, limited, count);
		if (c != 'x' && c != 'X')
		{
			if (type == 'i')
				base = 8;
		}
		else
		{
			/* A consumed hexadecimal prefix still needs a digit. */
			digit_seen = 0;
			c = o_next(&width, limited, count);
		}
	}
	else if (type == 'i')
		base = 10;

	while (c != EOF)
	{
		if (c >= '0' && c <= '9')
			digit = c - '0';
		else if (c >= 'a' && c <= 'f')
			digit = c - 'a' + 10;
		else if (c >= 'A' && c <= 'F')
			digit = c - 'A' + 10;
		else
			break;
		if (digit >= base)
			break;
		digit_seen = 1;
		if ((digit || significant) && significant < INT_DIGITS)
		{
			*bufp++ = c;
			significant++;
		}
		c = o_next(&width, limited, count);
	}

	if (c != EOF)
		_doscan_unget(c);
	if (!significant)
		*bufp++ = '0';
	*basep = base;
	*bufp = '\0';
	return digit_seen;
}

#if ACKCONF_WANT_STDIO_FLOAT
#ifdef ACK_DARWIN_DECIMAL_SCAN
static char* f_collect(int c, int width)
{
	char* bufp = inp_buf;
	int digit_seen = 0;

	if (c == '-' || c == '+')
	{
		*bufp++ = c;
		if (--width)
			c = _doscan_get();
	}

	while (width && isdigit(c))
	{
		digit_seen++;
		*bufp++ = c;
		if (--width)
			c = _doscan_get();
	}
	if (width && c == '.')
	{
		*bufp++ = c;
		if (--width)
			c = _doscan_get();
		while (width && isdigit(c))
		{
			digit_seen++;
			*bufp++ = c;
			if (--width)
				c = _doscan_get();
		}
	}

	if (!digit_seen)
	{
		if (width && c != EOF)
			_doscan_unget(c);
		return NULL;
	}
	else
		digit_seen = 0;

	if (width && (c == 'e' || c == 'E'))
	{
		*bufp++ = c;
		if (--width)
			c = _doscan_get();
		if (width && (c == '+' || c == '-'))
		{
			*bufp++ = c;
			if (--width)
				c = _doscan_get();
		}
		while (width && isdigit(c))
		{
			digit_seen++;
			*bufp++ = c;
			if (--width)
				c = _doscan_get();
		}
		if (!digit_seen)
		{
			if (width && c != EOF)
				_doscan_unget(c);
			return NULL;
		}
	}

	if (width && c != EOF)
		_doscan_unget(c);
	*bufp = '\0';
	return bufp - 1;
}
#else
struct float_input
{
	scan_count_t width;
	scan_count_t count;
	int limited;
	int current;
};

static int float_next(void* input)
{
	struct float_input* field = input;

	field->current = o_next(&field->width, field->limited, &field->count);
	return field->current;
}
#endif

#endif

/*
 * the routine that does the scanning 
 */

int _doscan(const char* format, va_list ap)
{
	int done = 0; /* number of items done */
	scan_count_t nrchars = 0; /* number of characters read */
	scan_count_t count; /* characters in an integer input item */
	int conv = 0; /* # of conversions */
	int base; /* conversion base */
	unsigned long val; /* an integer value */
	char* str; /* temporary pointer */
	char* tmp_string; /* ditto */
	scan_count_t width; /* width of field */
	int flags; /* some flags */
	int reverse; /* reverse the checking in [...] */
	int kind;
	int ic; /* the input character */

	if (!*format)
		return 0;

	while (1)
	{
		if (isspace((unsigned char)*format))
		{
			while (isspace((unsigned char)*format))
				format++; /* skip whitespace */
			ic = _doscan_get();
			nrchars++;
			while (isspace(ic))
			{
				ic = _doscan_get();
				nrchars++;
			}
			if (ic != EOF)
				_doscan_unget(ic);
			nrchars--;
		}
		if (!*format)
			break; /* end of format */

		if (*format != '%')
		{
			ic = _doscan_get();
			nrchars++;
			if (ic != (unsigned char)*format++)
			{
				if (ic != EOF)
					_doscan_unget(ic);
				nrchars--;
				break; /* error */
			}
			continue;
		}
		format++;
		if (*format == '%')
		{
			ic = _doscan_get();
			nrchars++;
			if (ic == '%')
			{
				format++;
				continue;
			}
			else
				break;
		}
		flags = 0;
		width = 0;
		if (*format == '*')
		{
			format++;
			flags |= FL_NOASSIGN;
		}
		if (isdigit((unsigned char)*format))
		{
			flags |= FL_WIDTHSPEC;
			for (; isdigit((unsigned char)*format); format++)
			{
				unsigned digit = *format - '0';
				/* Saturate an unrepresentable format width instead of
				 * wrapping it into a smaller, silently truncated field. */
				if (width > ((scan_count_t)-1 - digit) / 10)
					width = (scan_count_t)-1;
				else
					width = width * 10 + digit;
			}
		}

		switch (*format)
		{
			case 'h':
				if (format[1] == 'h')
				{
					flags |= FL_CHAR;
					format += 2;
				}
				else
				{
					flags |= FL_SHORT;
					format++;
				}
				break;
			case 'l':
#if _EM_LLSIZE == 8 && ACKCONF_WANT_STDIO_LONG_LONG
				if (format[1] == 'l')
				{
					flags |= FL_LONGLONG;
					format += 2;
				}
				else
#endif
				{
					flags |= FL_LONG;
					format++;
				}
				break;
			case 'L':
				flags |= FL_LONGDOUBLE;
				format++;
				break;
		}
		kind = *format;
		if ((kind != 'c') && (kind != '[') && (kind != 'n'))
		{
			do
			{
				ic = _doscan_get();
				nrchars++;
			} while (isspace(ic));
			if (ic == EOF)
				break; /* outer while */
		}
		else if (kind != 'n')
		{ /* %c or %[ */
			ic = _doscan_get();
			if (ic == EOF)
				break; /* outer while */
			nrchars++;
		}
		switch (kind)
		{
			default:
				/* not recognized, like %q */
				return conv || (ic != EOF) ? done : EOF;
				break;
			case 'n':
				if (!(flags & FL_NOASSIGN))
				{ /* silly, though */
					if (flags & FL_CHAR)
						*va_arg(ap, signed char*) = (signed char)nrchars;
					else if (flags & FL_SHORT)
						*va_arg(ap, short*) = (short)nrchars;
#if _EM_LLSIZE == 8 && ACKCONF_WANT_STDIO_LONG_LONG
					else if (flags & FL_LONGLONG)
						*va_arg(ap, long long*) = (long long)nrchars;
#endif
					else if (flags & FL_LONG)
						*va_arg(ap, long*) = (long)nrchars;
					else
						*va_arg(ap, int*) = (int)nrchars;
				}
				break;
			case 'p': /* pointer */
				set_pointer(flags);
			/* fallthrough */
			case 'b': /* binary */
			case 'd': /* decimal */
			case 'i': /* general integer */
			case 'o': /* octal */
			case 'u': /* unsigned */
			case 'x': /* hexadecimal */
			case 'X': /* ditto */
				if ((flags & FL_WIDTHSPEC) && !width)
					return done;

				if (!o_collect(ic, kind, width, flags & FL_WIDTHSPEC,
				        &base, &count))
					return done;

				/* The outer scanner already counted the first byte. */
				nrchars += count - 1;

				if (!(flags & FL_NOASSIGN))
				{
#if _EM_LLSIZE == 8 && ACKCONF_WANT_STDIO_LONG_LONG
					if (flags & FL_LONGLONG)
					{
						if (kind == 'd' || kind == 'i')
						{
							long long ll = strtoll(int_buf, &tmp_string, base);
							*va_arg(ap, long long*) = ll;
						}
						else
						{
							unsigned long long ll = strtoull(int_buf, &tmp_string, base);
							*va_arg(ap, unsigned long long*) = ll;
						}
					}
					else
#endif
					{
						if (kind == 'd' || kind == 'i')
							val = strtol(int_buf, &tmp_string, base);
						else
							val = strtoul(int_buf, &tmp_string, base);
						if (flags & FL_LONG)
							*va_arg(ap, unsigned long*) = (unsigned long)val;
						else if (flags & FL_CHAR)
							*va_arg(ap, unsigned char*) = (unsigned char)val;
						else if (flags & FL_SHORT)
							*va_arg(ap, unsigned short*) = (unsigned short)val;
						else
							*va_arg(ap, unsigned*) = (unsigned)val;
					}
				}
				break;
			case 'c':
				if (!(flags & FL_WIDTHSPEC))
					width = 1;
				if (!(flags & FL_NOASSIGN))
					str = va_arg(ap, char*);
				if (!width)
					return done;

				while (width && ic != EOF)
				{
					if (!(flags & FL_NOASSIGN))
						*str++ = (char)ic;
					if (--width)
					{
						ic = _doscan_get();
						nrchars++;
					}
				}

				if (width)
				{
					if (ic != EOF)
						_doscan_unget(ic);
					nrchars--;
				}
				break;
			case 's':
				if ((flags & FL_WIDTHSPEC) && !width)
					return done;
				if (!(flags & FL_NOASSIGN))
					str = va_arg(ap, char*);

				while (ic != EOF && !isspace(ic))
				{
					if (!(flags & FL_NOASSIGN))
						*str++ = (char)ic;
					if ((flags & FL_WIDTHSPEC) && --width == 0)
						break;
					ic = _doscan_get();
					nrchars++;
				}
				/* terminate the string */
				if (!(flags & FL_NOASSIGN))
					*str = '\0';
				if (!(flags & FL_WIDTHSPEC) || width)
				{
					if (ic != EOF)
						_doscan_unget(ic);
					nrchars--;
				}
				break;
			case '[':
				if ((flags & FL_WIDTHSPEC) && !width)
					return done;

				if (*++format == '^')
				{
					reverse = 1;
					format++;
				}
				else
					reverse = 0;

				for (str = Xtable; str < &Xtable[NR_CHARS]; str++)
					*str = 0;

				if (*format == ']')
					Xtable[*format++] = 1;

				while (*format && *format != ']')
				{
					int first = (unsigned char)*format++;

					Xtable[first] = 1;
					if (*format == '-')
					{
						int last = (unsigned char)*++format;

						if (last && last != ']' && last >= first)
						{
							while (++first <= last)
								Xtable[first] = 1;
							format++;
						}
						else
							Xtable['-'] = 1;
					}
				}
				if (!*format || !(Xtable[ic] ^ reverse))
				{
					if (ic != EOF)
						_doscan_unget(ic);
					return done;
				}

				if (!(flags & FL_NOASSIGN))
					str = va_arg(ap, char*);

				do
				{
					if (!(flags & FL_NOASSIGN))
						*str++ = (char)ic;
					if ((flags & FL_WIDTHSPEC) && --width == 0)
						break;
					ic = _doscan_get();
					nrchars++;
				} while (ic != EOF && (Xtable[ic] ^ reverse));

				if (!(flags & FL_WIDTHSPEC) || width)
				{
					if (ic != EOF)
						_doscan_unget(ic);
					nrchars--;
				}
				if (!(flags & FL_NOASSIGN))
				{ /* terminate string */
					*str = '\0';
				}
				break;
#if ACKCONF_WANT_STDIO_FLOAT
			case 'e':
			case 'E':
			case 'f':
			case 'F':
			case 'g':
			case 'G':
			{
#ifdef ACK_DARWIN_DECIMAL_SCAN
				char* end;

				if (!(flags & FL_WIDTHSPEC) || width > DECIMAL_FIELD_LIMIT)
					width = DECIMAL_FIELD_LIMIT;
				if (!width || !(end = f_collect(ic, width)))
					return done;
				nrchars += end - inp_buf;
				if (!(flags & FL_NOASSIGN))
				{
					double value = strtod(inp_buf, NULL);
#else
				struct float_input field;
				struct EXTEND number;
				int valid;

				if ((flags & FL_WIDTHSPEC) && !width)
					return done;
				field.width = width;
				field.count = 0;
				field.limited = flags & FL_WIDTHSPEC;
				field.current = ic;
				valid = _ext_read_decimal(ic, float_next, &field,
				    (flags & FL_NOASSIGN) ? NULL : &number, NULL);
				if (field.current != EOF)
					_doscan_unget(field.current);
				if (!valid)
					return done;

				/* The outer scanner already counted the first byte. */
				nrchars += field.count - 1;
				if (!(flags & FL_NOASSIGN))
				{
					double value = _ext_dbl_cvt(&number);

#endif
					if (flags & FL_LONGDOUBLE)
						*va_arg(ap, long double*) = (long double)value;
					else if (flags & FL_LONG)
						*va_arg(ap, double*) = value;
					else
						*va_arg(ap, float*) = (float)value;
				}
				break;
			}
#endif
		} /* end switch */
		conv++;
		if (!(flags & FL_NOASSIGN) && kind != 'n')
			done++;
		format++;
	}
	return conv || (ic != EOF) ? done : EOF;
}

#endif
