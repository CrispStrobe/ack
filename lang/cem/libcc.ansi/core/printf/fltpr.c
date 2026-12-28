/*
 * fltpr.c - print floating point numbers
 */
/* $Id$ */

#include <stdarg.h>
#include <string.h>
#include <float.h>
#include <math.h>
#include "doprnt.h"

#if ACKCONF_WANT_STDIO && ACKCONF_WANT_STDIO_FLOAT

/* A finite double is m * 2^e. For negative e, the exact decimal
 * numerator is m * 5^-e. Including subnormals, binary64 needs at most
 * 767 digits and binary32 at most 112. Keep four digits per limb.
 */
#if _EM_DSIZE == 4
#define DEC_DIGITS 112
#else
#define DEC_DIGITS 768
#endif

#define RADIX 10000UL

struct decimal
{
	char* digits;
	int length;
	int point;
};

static int multiply(unsigned short* limbs, int used, unsigned int factor, unsigned long carry)
{
	int i;

	for (i = 0; i < used; i++)
	{
		carry += (unsigned long)limbs[i] * factor;
		limbs[i] = carry % RADIX;
		carry /= RADIX;
	}
	while (carry)
	{
		limbs[used++] = carry % RADIX;
		carry /= RADIX;
	}
	return used;
}

static struct decimal decimal_digits(double value)
{
	static unsigned short limbs[DEC_DIGITS / 4];
	static char digits[DEC_DIGITS];
	struct decimal result;
	char* end = digits + sizeof digits;
	char* p = end;
	int used = 1;
	int exponent, scale, i;

	limbs[0] = 0;
	value = frexp(value, &exponent);
	while (value != 0.0)
	{
		unsigned int bit;

		value *= 2.0;
		bit = value >= 1.0;
		value -= bit;
		used = multiply(limbs, used, 2, bit);
		exponent--;
	}

	scale = 0;
	while (exponent >= 13)
	{
		used = multiply(limbs, used, 8192, 0);
		exponent -= 13;
	}
	while (exponent > 0)
	{
		used = multiply(limbs, used, 2, 0);
		exponent--;
	}
	while (exponent <= -6)
	{
		used = multiply(limbs, used, 15625, 0);
		exponent += 6;
		scale += 6;
	}
	while (exponent < 0)
	{
		used = multiply(limbs, used, 5, 0);
		exponent++;
		scale++;
	}

	for (i = 0; i < used; i++)
	{
		unsigned int limb = limbs[i];
		int remaining = 4;

		do
		{
			*--p = '0' + limb % 10;
			limb /= 10;
			remaining--;
		} while (limb || (i < used - 1 && remaining));
	}
	result.digits = p;
	result.length = end - p;
	result.point = result.length - scale;
	return result;
}

/* Round to nearest, breaking ties toward the even retained digit. */
static void round_digits(struct decimal* number, int keep)
{
	char* digits = number->digits;
	int round_up = 0;
	int i;

	if (keep >= number->length)
		return;
	if (keep >= 0)
	{
		i = keep + 1;
		while (i < number->length && digits[i] == '0')
			i++;
		round_up = digits[keep] > '5' ||
		    (digits[keep] == '5' &&
		        (i < number->length || (keep && (digits[keep - 1] - '0') % 2)));
	}
	if (round_up)
	{
		i = keep;
		while (i && digits[i - 1] == '9')
			digits[--i] = '0';
		if (i)
			digits[i - 1]++;
		else
		{
			digits[0] = '1';
			number->point++;
			keep = 1;
		}
	}
	else if (keep <= 0)
	{
		digits[0] = '0';
		number->point = 1;
		keep = 1;
	}
	number->length = keep;
}

static char* write_exponent(char* s, int exponent, char letter)
{
	*s++ = letter;
	if (exponent < 0)
	{
		*s++ = '-';
		exponent = -exponent;
	}
	else
		*s++ = '+';
	if (exponent >= 100)
	{
		*s++ = '0' + exponent / 100;
		exponent %= 100;
	}
	*s++ = '0' + exponent / 10;
	*s++ = '0' + exponent % 10;
	return s;
}

char* _f_print_decimal(va_list* ap, int* field_flags, char* s, char c, int precision,
    struct _printf_float_tail* tail)
{
	int flags = *field_flags;
	int general = c == 'g' || c == 'G';
	int scientific = c == 'e' || c == 'E';
	int upper = c == 'E' || c == 'F' || c == 'G';
	int negative, i, fractional;
	double value;
	struct decimal number;

	if (flags & FL_LONGDOUBLE)
		value = (double)va_arg(*ap, long double);
	else
		value = va_arg(*ap, double);

	negative = value < 0.0;
#if !defined(__vax) && !defined(__pdp)
	if (value == 0.0)
	{
		static const double negative_zero = -0.0;

		negative = memcmp(&value, &negative_zero, sizeof value) == 0;
	}
#endif
	if (negative)
		*s++ = '-';
	else if (flags & FL_SIGN)
		*s++ = '+';
	else if (flags & FL_SPACE)
		*s++ = ' ';

	if (value != value || value > DBL_MAX || value < -DBL_MAX)
	{
		const char* text = value != value ? (upper ? "NAN" : "nan") : (upper ? "INF" : "inf");

		while (*text)
			*s++ = *text++;
		*field_flags &= ~FL_ZEROFILL;
		tail->suffix = s;
		return s;
	}

	number = decimal_digits(negative ? -value : value);
	if (general)
		round_digits(&number, precision);
	else if (scientific)
	{
		if (precision < number.length - 1)
			round_digits(&number, precision + 1);
	}
	else if (precision < number.length - number.point)
		round_digits(&number, number.point + precision);

	/* Integer and fractional zeroes can be produced from their positions. */
	while (number.length > 1 && number.digits[number.length - 1] == '0')
		number.length--;

	if (general)
		scientific = number.point <= -4 || number.point > precision;
	if (scientific)
	{
		int digits = number.length - 1;

		*s++ = number.digits[0];
		if (digits || (flags & FL_ALT) || (!general && precision))
			*s++ = '.';
		for (i = 1; i < number.length; i++)
			*s++ = number.digits[i];
		if (general)
			tail->zeroes = (flags & FL_ALT) ? precision - number.length : 0;
		else
			tail->zeroes = precision - digits;
		tail->suffix = s;
		return write_exponent(s, number.point - 1, upper ? 'E' : 'e');
	}

	if (number.point <= 0)
		*s++ = '0';
	for (i = 0; i < number.point; i++)
		*s++ = i < number.length ? number.digits[i] : '0';

	fractional = number.length - number.point;
	if (fractional < 0)
		fractional = 0;
	if (!general && fractional > precision)
		fractional = precision;
	if (fractional || (flags & FL_ALT) || (!general && precision))
		*s++ = '.';
	for (i = 0; i < fractional; i++)
	{
		int index = number.point + i;

		*s++ = index < 0 ? '0' : number.digits[index];
	}
	if (general && (flags & FL_ALT))
	{
		int shown = number.point > number.length ? number.point : number.length;

		tail->zeroes = precision - shown;
	}
	else if (!general)
		tail->zeroes = precision - fractional;
	tail->suffix = s;
	return s;
}
#endif
