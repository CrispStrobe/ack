/** @file
 *  Sources of the "INTEGER ARITHMETIC" group instructions
 */

/* $Id$ */

#include "em_abs.h"
#include "logging.h"
#include "global.h"
#include "log.h"
#include "mem.h"
#include "trap.h"
#include "warn.h"
#include "text.h"
#include "fra.h"
#include "switch.h"

static long adi(long, long, size), sbi(long, long, size), dvi(long, long, size);
static long mli(long, long, size), rmi(long, long), ngi(long, size);
static long sli(long, long, size);
static long shift_distance(long, size);

#define SIGN_BIT64 (UINT64_C(1) << 63)

/* Compute in unsigned bits so that masked overflow wraps on every host. */
static void push_signed64(uint64_t result, int overflow)
{
	if (overflow && must_test && !(IgnMask & BIT(EIOVFL)))
		trap(EIOVFL);
	upush64(result);
}

/** ADI w: Addition (*) */
void DoADI(size l)
{
	long t;

	LOG(("@I6 DoADI(%ld)", l));
	if (l == 8)
	{
		uint64_t right = upop64();
		uint64_t left = upop64();
		uint64_t result = left + right;

		spoilFRA();
		/* Overflow if both operands have the opposite sign to the sum. */
		push_signed64(result, (((left ^ result) & (right ^ result)) & SIGN_BIT64) != 0);
		return;
	}
	t = spop(arg_wi(l));
	spoilFRA();
	npush(adi(spop(l), t, l), l);
}

/** SBI w: Subtraction (*) */
void DoSBI(size l)
{
	long t;

	LOG(("@I6 DoSBI(%ld)", l));
	if (l == 8)
	{
		uint64_t right = upop64();
		uint64_t left = upop64();
		uint64_t result = left - right;

		spoilFRA();
		/* Overflow if the signs differ and the result changes the left sign. */
		push_signed64(result, (((left ^ right) & (left ^ result)) & SIGN_BIT64) != 0);
		return;
	}
	t = spop(arg_wi(l));
	spoilFRA();
	npush(sbi(spop(l), t, l), l);
}

/** MLI w: Multiplication (*) */
void DoMLI(size l)
{
	long t;

	LOG(("@I6 DoMLI(%ld)", l));
	if (l == 8)
	{
		uint64_t right = upop64();
		uint64_t left = upop64();
		uint64_t abs_left = (left & SIGN_BIT64) ? -left : left;
		uint64_t abs_right = (right & SIGN_BIT64) ? -right : right;
		uint64_t limit = ((left ^ right) & SIGN_BIT64) ? SIGN_BIT64 : SIGN_BIT64 - 1;
		spoilFRA();
		/* Classic images obey TEST/SIM just like ADI/SBI/NGI. The bounded
		 * 4/8 tracer remains checked even without a classic TEST header.
		 * Unsigned multiplication supplies the low bits when overflow is ignored. */
		if (abs_left && abs_right > limit / abs_left
		    && (must_test || psize == 8) && !(IgnMask & BIT(EIOVFL)))
			trap(EIOVFL);
		upush64(left * right);
		return;
	}
	t = spop(arg_wi(l));
	spoilFRA();
	npush(mli(spop(l), t, l), l);
}

/** DVI w: Division (*) */
void DoDVI(size l)
{
	long t;

	LOG(("@I6 DoDVI(%ld)", l));
	if (l == 8)
	{
		uint64_t right = upop64();
		uint64_t left = upop64();
		uint64_t abs_left = (left & SIGN_BIT64) ? -left : left;
		uint64_t abs_right = (right & SIGN_BIT64) ? -right : right;
		uint64_t quotient;
		spoilFRA();
		if (right == 0)
		{
			if (!(IgnMask & BIT(EIDIVZ)))
				trap(EIDIVZ); /* Also leaves this instruction for a handled trap. */
			upush64(UINT64_C(0));
			return;
		}
		/* Divide unsigned magnitudes, then restore the sign. This truncates
		 * toward zero without evaluating signed host INT64_MIN / -1. */
		quotient = abs_left / abs_right;
		if ((left ^ right) & SIGN_BIT64)
			quotient = -quotient;
		push_signed64(quotient, left == SIGN_BIT64 && right == UINT64_MAX);
		return;
	}
	t = spop(arg_wi(l));
	spoilFRA();
	npush(dvi(spop(l), t, l), l);
}

/** RMI w: Remainder (*) */
void DoRMI(size l)
{
	long t;

	LOG(("@I6 DoRMI(%ld)", l));
	if (l == 8)
	{
		uint64_t right = upop64();
		uint64_t left = upop64();
		uint64_t abs_left = (left & SIGN_BIT64) ? -left : left;
		uint64_t abs_right = (right & SIGN_BIT64) ? -right : right;
		uint64_t remainder;
		spoilFRA();
		if (right == 0)
		{
			if (!(IgnMask & BIT(EIDIVZ)))
				trap(EIDIVZ);
			upush64(UINT64_C(0));
			return;
		}
		/* The remainder has the dividend's sign and always fits, even
		 * for MIN / -1. Avoid signed host division/remainder overflow. */
		remainder = abs_left % abs_right;
		upush64((left & SIGN_BIT64) ? -remainder : remainder);
		return;
	}
	t = spop(arg_wi(l));
	spoilFRA();
	npush(rmi(spop(l), t), l);
}

/** NGI w: Negate (two's complement) (*) */
void DoNGI(size l)
{
	LOG(("@I6 DoNGI(%ld)", l));
	spoilFRA();
	if (l == 8)
	{
		uint64_t value = upop64();
		push_signed64(-value, value == SIGN_BIT64);
		return;
	}
	l = arg_wi(l);
	npush(ngi(spop(l), l), l);
}

/** SLI w: Shift left (*) */
void DoSLI(size l)
{
	long t = swpop();

	LOG(("@I6 DoSLI(%ld)", l));
	spoilFRA();
	if (l == 8)
	{
		uint64_t bits = upop64();
		uint64_t magnitude = (bits & SIGN_BIT64) ? -bits : bits;
		uint64_t limit = (bits & SIGN_BIT64) ? SIGN_BIT64 : SIGN_BIT64 - 1;
		t = shift_distance(t, l);
		/* Compare magnitudes before shifting. Unsigned bits preserve the
		 * wrapped result without shifting a negative host integer. */
		push_signed64(bits << t, magnitude > (limit >> t));
		return;
	}
	l = arg_wi(l);
	npush(sli(spop(l), t, l), l);
}

/* Clamp even when diagnostics are disabled: C requires an in-range count. */
static long shift_distance(long count, size width)
{
	if (count < 0)
	{
#ifdef LOGGING
		if (must_test)
			warning(WSHNEG);
#endif
		return 0;
	}
	if (count >= width * 8)
	{
#ifdef LOGGING
		if (must_test)
			warning(WSHLARGE);
#endif
		return width * 8 - 1;
	}
	return count;
}

/** SRI w: Arithmetic shift right, with a signed word count. */
void DoSRI(size l)
{
	long count = swpop();
	long value;

	LOG(("@I6 DoSRI(%ld)", l));
	spoilFRA();
	if (l == 8)
	{
		uint64_t bits = upop64();
		count = shift_distance(count, l);
		/* Complementing before and after a logical shift fills with ones. */
		upush64((bits >> 63) ? ~(~bits >> count) : bits >> count);
		return;
	}
	l = arg_wi(l);
	value = spop(l);
	count = shift_distance(count, l);
	/* -1 - value is nonnegative even for the most negative host long. */
	npush(value < 0 ? -1 - ((-1 - value) >> count) : value >> count, l);
}

#define i_maxs(n) ((n == 2) ? I_MAXS2 : I_MAXS4)
#define i_mins(n) ((n == 2) ? I_MINS2 : I_MINS4)

/** Returns "w1" + "w2". */
static long adi(long w1, long w2, size nbytes)
{
	if (must_test && !(IgnMask & BIT(EIOVFL)))
	{
		if (w1 > 0 && w2 > 0)
		{
			if (i_maxs(nbytes) - w1 < w2)
				trap(EIOVFL);
		}
		else if (w1 < 0 && w2 < 0)
		{
			if (i_mins(nbytes) - w1 > w2)
				trap(EIOVFL);
		}
	}
	return (long)((unsigned long)w1 + (unsigned long)w2);
}

/** Returns "w1" - "w2" */
static long sbi(long w1, long w2, size nbytes)
{
	if (must_test && !(IgnMask & BIT(EIOVFL)))
	{
		if (w2 < 0 && w1 > 0)
		{
			if (i_maxs(nbytes) + w2 < w1)
				trap(EIOVFL);
		}
		else if (w2 > 0 && w1 < 0)
		{
			if (i_mins(nbytes) + w2 > w1)
			{
				trap(EIOVFL);
			}
		}
	}
	return (long)((unsigned long)w1 - (unsigned long)w2);
}

#define labs(w) ((w < 0) ? (-w) : w)

/** Returns "w1" * "w2" */
static long mli(long w1, long w2, size nbytes)
{
	if (w1 == 0 || w2 == 0)
		return (0L);

	if (must_test && !(IgnMask & BIT(EIOVFL)))
	{
		if ((w1 > 0 && w2 > 0) || (w2 < 0 && w1 < 0))
		{
			if (w1 == i_mins(nbytes) || w2 == i_mins(nbytes)
			    || (i_maxs(nbytes) / labs(w1)) < labs(w2))
			{
				trap(EIOVFL);
			}
		}
		else if (w1 > 0)
		{
			if (i_mins(nbytes) / w1 > w2)
				trap(EIOVFL);
		}
		else if (i_mins(nbytes) / w2 > w1)
		{
			trap(EIOVFL);
		}
	}
	return (long)((unsigned long)w1 * (unsigned long)w2);
}

static long dvi(long w1, long w2, size nbytes)
{
	if (w2 == 0)
	{
		if (!(IgnMask & BIT(EIDIVZ)))
		{
			trap(EIDIVZ);
		}
		else
			return (0L);
	}

	/* Check for division overflow. */
	if ((w1 == i_mins(nbytes)) && (w2 == -1))
	{
		if (must_test && !(IgnMask & BIT(EIOVFL)))
		{
			trap(EIOVFL);
		}
		else
			return i_mins(nbytes);
	}

	return (w1 / w2);
}

static long rmi(long w1, long w2)
{
	if (w2 == 0)
	{
		if (!(IgnMask & BIT(EIDIVZ)))
		{
			trap(EIDIVZ);
		}
		else
			return (0L);
	}
	/* LONG_MIN % -1 is undefined in C although the EM result is zero. */
	if (w2 == -1)
		return 0L;
	return (w1 % w2);
}

static long ngi(long w1, size nbytes)
{
	if (must_test && !(IgnMask & BIT(EIOVFL)))
	{
		if (w1 == i_mins(nbytes))
		{
			trap(EIOVFL);
		}
	}
	return (long)(0UL - (unsigned long)w1);
}

/** "w1" << "w2" */
static long sli(long w1, long w2, size nbytes)
{
	w2 = shift_distance(w2, nbytes);
	if (must_test && !(IgnMask & BIT(EIOVFL)))
	{
		/* check overflow */

		/* If the value is positive, then check, this is taken
		 * from rule INT32-C of SEI website.
		 */
		if ((w1 >= 0) && (w1 > (i_maxs(nbytes) >> w2)))
		{
			trap(EIOVFL);
		}

		if ((w1 < 0) && (w1 < (-1L - ((-1L - i_mins(nbytes)) >> w2))))
		{
			trap(EIOVFL);
		}
	}

	/* calculate result without signed left-shift UB */
	return (long)((unsigned long)w1 << w2);
}
