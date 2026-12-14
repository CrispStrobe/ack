/** @file
 * Sources of the "CONVERT" group instructions
 */

/* $Id$ */

#include "em_abs.h"
#include "nofloat.h"
#include "global.h"
#include "log.h"
#include "mem.h"
#include "trap.h"
#include "text.h"
#include "fra.h"
#include "warn.h"
#include "stack.h"
#include "switch.h"

void DoCII(void)
{
	/* CII -: Convert integer to integer (*). Small sources occupy one
	 * stack word; destinations must contain whole words. Keep all value
	 * operations unsigned so eight-byte signed minimum is representable
	 * on both long32 and long64 hosts. */
	unsigned long newsize = uwpop();
	unsigned long oldsize = uwpop();
	uint64_t value;

	LOG(("@C6 DoCII()"));
	spoilFRA();
	/* Validate each width separately. A decimal pair key aliases invalid
	 * widths (for example 1 -> 14 and 2 -> 4). Unsigned width loads also
	 * reject negative model words without signed host arithmetic. */
	if (!(oldsize == 1 || oldsize == 2 || oldsize == 4 || oldsize == 8)
	    || !(newsize == (unsigned long)wsize || newsize == 4 || newsize == 8))
	{
		wtrap(WILLCONV, EILLINS);
		return;
	}
	if (oldsize == newsize)
		return;

	value = oldsize == 8 ? upop64() : upop((size)oldsize);
	if (oldsize < 8 && (value & (UINT64_C(1) << (8 * oldsize - 1))))
		value |= UINT64_MAX << (8 * oldsize);

	if (newsize < oldsize && must_test && !(IgnMask & BIT(ECONV)))
	{
		uint64_t sign = UINT64_C(1) << (8 * newsize - 1);
		uint64_t mask = (sign << 1) - 1;
		uint64_t restored = value & mask;

		if (restored & sign)
			restored |= ~mask;
		if (restored != value)
			trap(ECONV);
	}

	if (newsize == 8)
		upush64(value);
	else
	{
		/* Form a representable signed long from the low 32 bits instead
		 * of narrowing an out-of-range unsigned value to a long32 host. */
		long low = (long)(value & UINT64_C(0x7fffffff));
		if (value & UINT64_C(0x80000000))
			low += I_MINS4;
		npush(low, (size)newsize);
	}
}

void DoCUI(void)
{
	/* CUI -: Convert unsigned to integer (*). Both widths contain whole
	 * EM words. Keep the source unsigned until the destination range is
	 * checked, including equal-width conversions. */
	unsigned long newsize = uwpop();
	unsigned long oldsize = uwpop();
	uint64_t value;

	LOG(("@C6 DoCUI()"));
	spoilFRA();
	/* Check widths separately: the old decimal pair key accepted invalid
	 * aliases such as 3 -> 14 as 4 -> 4. Unsigned size words also avoid
	 * signed host overflow for malformed negative encodings. */
	if (!(oldsize == (unsigned long)wsize || oldsize == 4 || oldsize == 8)
	    || !(newsize == (unsigned long)wsize || newsize == 4 || newsize == 8))
	{
		wtrap(WILLCONV, EILLINS);
		return;
	}

	value = oldsize == 8 ? upop64() : upop((size)oldsize);
	if (must_test && !(IgnMask & BIT(ECONV)))
	{
		uint64_t maximum = (UINT64_C(1) << (8 * newsize - 1)) - 1;
		if (value > maximum)
			trap(ECONV);
	}

	if (newsize == 8)
		upush64(value);
	else
	{
		/* Preserve low destination bits without converting an out-of-range
		 * unsigned value to signed long on long32 hosts. */
		long low = (long)(value & UINT64_C(0x7fffffff));
		if (value & UINT64_C(0x80000000))
			low += I_MINS4;
		npush(low, (size)newsize);
	}
}

void DoCFI(void)
{
	/* CFI -: Convert floating to integer (*) */
#ifndef NOFLOAT
	int newsize = swpop();
	double f;

	LOG(("@C6 DoCFI()"));
	spoilFRA();
	switch ((int)(10 * swpop() + newsize))
	{
		case 42:
			if (wsize == 4)
			{
				wtrap(WILLCONV, EILLINS);
			}
			f = fpop(4L);
			if (must_test && !(IgnMask & BIT(ECONV)))
			{
				if (f <= (FL_MINS2 - 1.0) || f > FL_MAXS2)
					trap(ECONV);
			}
			npush((long)f, 2L);
			return;
		case 44:
			f = fpop(4L);
			if (must_test && !(IgnMask & BIT(ECONV)))
			{
				if (f <= (FL_MINS4 - 1.0) || f > FL_MAXS4)
					trap(ECONV);
			}
			npush((long)f, 4L);
			return;
		case 82:
			if (wsize == 4)
			{
				wtrap(WILLCONV, EILLINS);
			}
			f = fpop(8L);
			if (must_test && !(IgnMask & BIT(ECONV)))
			{
				if (f <= (FL_MINS2 - 1.0) || f > FL_MAXS2)
					trap(ECONV);
			}
			npush((long)f, 2L);
			return;
		case 84:
			f = fpop(8L);
			if (must_test && !(IgnMask & BIT(ECONV)))
			{
				if (f <= (FL_MINS4 - 1.0) || f > FL_MAXS4)
					trap(ECONV);
			}
			npush((long)f, 4L);
			return;
		default:
			wtrap(WILLCONV, EILLINS);
	}
#else /* NOFLOAT */
	nofloat();
#endif /* NOFLOAT */
}

#ifndef NOFLOAT
/* Round the magnitude directly to the destination significand. Going via
 * a rounded double can move an integer onto a binary32 halfway point.
 * The scale is at most 2^40. Both factors and their product are exact in
 * double, even when rounding UINT64_MAX up to 2^64. */
static double rounded_magnitude(uint64_t value, unsigned precision)
{
	uint64_t significand = value;
	uint64_t scale = 1;
	uint64_t limit = UINT64_C(1) << precision;
	uint64_t remainder;

	if (value < limit)
		return (double)value;
	while (significand >= limit)
	{
		significand >>= 1;
		scale <<= 1;
	}

	remainder = value & (scale - 1);
	if (remainder > scale / 2 || (remainder == scale / 2 && (significand & 1)))
		significand++;
	return (double)significand * (double)scale;
}

static void integer_to_float(int is_signed)
{
	unsigned long newsize = uwpop();
	unsigned long oldsize = uwpop();
	uint64_t value, sign;
	int negative;
	double result;

	spoilFRA();
	/* Check each width before touching the operand. Decimal dispatch
	 * used to accept malformed pairs such as 3 -> 14 as 4 -> 4. */
	if (!(oldsize == (unsigned long)wsize || oldsize == 4 || oldsize == 8)
	    || !(newsize == 4 || newsize == 8))
	{
		wtrap(WILLCONV, EILLINS);
		return;
	}

	value = oldsize == 8 ? upop64() : upop((size)oldsize);
	sign = UINT64_C(1) << (8 * oldsize - 1);
	negative = is_signed && (value & sign);
	if (negative)
		/* Magnitude of a two's-complement negative, including INT64_MIN. */
		value = sign - (value ^ sign);

	result = rounded_magnitude(value, newsize == 4 ? 24 : 53);
	fpush(negative ? -result : result, (size)newsize);
}
#endif /* NOFLOAT */

void DoCIF(void)
{
#ifndef NOFLOAT
	LOG(("@C6 DoCIF()"));
	integer_to_float(1);
#else
	nofloat();
#endif
}

void DoCUF(void)
{
#ifndef NOFLOAT
	LOG(("@C6 DoCUF()"));
	integer_to_float(0);
#else
	nofloat();
#endif
}

#ifndef NOFLOAT
/* Convert IEEE representations using integer arithmetic. In particular,
 * narrowing must not evaluate an out-of-range host float cast, and NaN
 * payloads must not depend on host arithmetic or signalling-NaN handling.
 * Actual format changes preserve the sign and high payload bits, and set
 * the destination's quiet bit. Equal-width CFF never reaches these helpers.
 */
static uint64_t float32_to_float64_bits(uint64_t value)
{
	uint64_t sign = (value & UINT64_C(0x80000000)) << 32;
	uint64_t fraction = value & UINT64_C(0x7fffff);
	unsigned exponent = (unsigned)((value >> 23) & 255);

	if (exponent == 255)
	{
		return sign | UINT64_C(0x7ff0000000000000)
		    | (fraction ? (fraction << 29) | UINT64_C(0x8000000000000) : 0);
	}
	if (exponent == 0)
	{
		if (fraction == 0)
			return sign;
		/* Every binary32 subnormal is a normal binary64 value. */
		exponent = 897;
		while (!(fraction & UINT64_C(0x800000)))
		{
			fraction <<= 1;
			exponent--;
		}
		fraction &= UINT64_C(0x7fffff);
	}
	else
		exponent += 896;
	return sign | ((uint64_t)exponent << 52) | (fraction << 29);
}

/* The callers use shifts 29 through 53. Round to nearest, ties to even. */
static uint64_t rounded_right_shift(uint64_t value, unsigned shift)
{
	uint64_t half = UINT64_C(1) << (shift - 1);
	uint64_t remainder = value & ((half << 1) - 1);
	uint64_t result = value >> shift;

	if (remainder > half || (remainder == half && (result & 1)))
		result++;
	return result;
}

static uint64_t float64_to_float32_bits(uint64_t value)
{
	uint64_t sign = (value >> 32) & UINT64_C(0x80000000);
	uint64_t fraction = value & UINT64_C(0xfffffffffffff);
	uint64_t significand;
	unsigned exponent = (unsigned)((value >> 52) & 2047);

	if (exponent == 2047)
	{
		return sign | UINT64_C(0x7f800000)
		    | (fraction ? (fraction >> 29) | UINT64_C(0x400000) : 0);
	}
	/* Below 2^-150 the result is signed zero; at or above 2^128 it
	 * is signed infinity. The boundary bins are rounded below. This
	 * also handles binary64 subnormals without an oversized shift. */
	if (exponent < 873)
		return sign;
	if (exponent > 1150)
		return sign | UINT64_C(0x7f800000);

	significand = fraction | UINT64_C(0x10000000000000);
	if (exponent < 897)
	{
		/* Round in units of the binary32 subnormal quantum 2^-149.
		 * Carry into bit 23 naturally produces the minimum normal. */
		return sign | rounded_right_shift(significand, 926 - exponent);
	}
	/* Include the implicit leading bit in the addition. A rounding
	 * carry increments the exponent, including maximum finite -> inf. */
	return sign | (((uint64_t)(exponent - 897) << 23)
	               + rounded_right_shift(significand, 29));
}
#endif /* NOFLOAT */

void DoCFF(void)
{
	/* CFF -: Convert floating to floating (*) */
#ifndef NOFLOAT
	unsigned long newsize = uwpop();
	unsigned long oldsize = uwpop();
	uint64_t value;

	LOG(("@C6 DoCFF()"));
	spoilFRA();
	/* Validate each width before accessing the operand. The decimal
	 * dispatch key used to alias malformed pairs such as 3 -> 14. */
	if (!(oldsize == 4 || oldsize == 8) || !(newsize == 4 || newsize == 8))
	{
		wtrap(WILLCONV, EILLINS);
		return;
	}
	/* Preserve all bytes, including signalling NaNs, for identity CFF. */
	if (oldsize == newsize)
		return;
	value = fpop_bits((size)oldsize);
	value = oldsize == 4 ? float32_to_float64_bits(value) : float64_to_float32_bits(value);
	fpush_bits(value, (size)newsize);
#else /* NOFLOAT */
	nofloat();
#endif /* NOFLOAT */
}

void DoCIU(void)
{
	/* CIU -: Convert integer to unsigned. Raw EM preserves the unsigned
	 * source bits when widening; the C frontend performs any required
	 * signed widening with CII first. Value conversion is unchecked. */
	unsigned long newsize = uwpop();
	unsigned long oldsize = uwpop();
	uint64_t value;

	LOG(("@C6 DoCIU()"));
	spoilFRA();
	/* Validate whole-word widths independently before reading the value.
	 * Decimal pair dispatch would accept aliases such as 3 -> 14, and
	 * unsigned width loads avoid signed host arithmetic for malformed words. */
	if (!(oldsize == (unsigned long)wsize || oldsize == 4 || oldsize == 8)
	    || !(newsize == (unsigned long)wsize || newsize == 4 || newsize == 8))
	{
		wtrap(WILLCONV, EILLINS);
		return;
	}
	if (oldsize == newsize)
		return;

	value = oldsize == 8 ? upop64() : upop((size)oldsize);
	if (newsize == 8)
		upush64(value);
	else
	{
		/* Keep the low destination bits without narrowing an out-of-range
		 * unsigned value to signed long on long32 hosts. */
		long low = (long)(value & UINT64_C(0x7fffffff));
		if (value & UINT64_C(0x80000000))
			low += I_MINS4;
		npush(low, (size)newsize);
	}
}

/* CUU accepts whole EM words, up to the fixed eight-byte integer width. */
static int cuu_width(size n)
{
	return n == wsize || n == 4 || n == 8;
}

void DoCUU(void)
{
	size newsize = swpop();
	size oldsize = swpop();
	uint64_t value;

	LOG(("@C6 DoCUU()"));
	spoilFRA();
	if (!cuu_width(oldsize) || !cuu_width(newsize))
	{
		wtrap(WILLCONV, EILLINS);
		return;
	}
	if (oldsize == newsize)
		return;

	value = oldsize == 8 ? upop64() : upop(oldsize);
	if (newsize == 8)
		upush64(value);
	else
		npush((long)(uint32_t)value, newsize);
}

void DoCFU(void)
{
	/* CFU -: Convert floating to unsigned */
#ifndef NOFLOAT
	int newsize = swpop();
	double f;

	LOG(("@C6 DoCFU()"));
	spoilFRA();
	switch ((int)(10 * swpop() + newsize))
	{
		case 42:
			if (wsize == 4)
			{
				wtrap(WILLCONV, EILLINS);
			}
			f = fpop(4L);
			npush((unsigned long)f, 2L);
			return;
		case 44:
			f = fpop(4L);
			npush((unsigned long)f, 4L);
			return;
		case 82:
			if (wsize == 4)
			{
				wtrap(WILLCONV, EILLINS);
			}
			f = fpop(8L);
			npush((unsigned long)f, 2L);
			return;
		case 84:
			f = fpop(8L);
			npush((unsigned long)f, 4L);
			return;
		default:
			wtrap(WILLCONV, EILLINS);
	}
#else /* NOFLOAT */
	nofloat();
#endif /* NOFLOAT */
}
