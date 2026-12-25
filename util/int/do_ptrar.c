/** @file
 *  Sources of the "POINTER ARITHMETIC" group instructions
 */

/* $Id$ */

#include "em_abs.h"
#include "segcheck.h"
#include "global.h"
#include "segment.h"
#include "log.h"
#include "mem.h"
#include "trap.h"
#include "warn.h"
#include "text.h"
#include "fra.h"
#include "switch.h"

#define sbs(t, s) ((s) - (t))

#ifdef SEGCHECK

#define check_seg(s1, s2, w)                                                                       \
	if (s1 != s2)                                                                                  \
	{                                                                                              \
		warning(w);                                                                                \
	}

#else

#define check_seg(s1, s2, w)

#endif /* SEGCHECK */

/* offset_bits is a sign-extended two's-complement displacement. Add it
 * without signed overflow. The pointer store takes the low psize bytes;
 * keep the legacy segment check on the pre-store value for narrow models. */
static void add_displacement(ptr base, uint64_t offset_bits)
{
	ptr result = (ptr)((uint64_t)base + offset_bits);

	check_seg(ptr2seg(base), ptr2seg(result), WSEGADP);
	st_stdp(SP, result);
}

/** ADP f: Add f to pointer on top of stack */
void DoADP(long l)
{
	ptr t = st_lddp(SP);

	LOG(("@R6 DoADP(%ld)", l));
	spoilFRA();
	if (t == 0)
	{
		warning(WNULLPA);
	}
	l = arg_f(l);
	add_displacement(t, (uint64_t)l);
}

/** ADS w: Add w-byte value and pointer */
void DoADS(size l)
{
	uint64_t displacement = 0;
	long narrow = 0;
	ptr s;

	/* Only the 4/8 model accepts an eight-byte displacement here. A
	 * four-byte ADS on that model must extend from bit 31, not bit 63. */
	if (psize == 8)
	{
		if (l == 8)
			displacement = upop64();
		else
		{
			l = arg_wi(l);
			displacement = (uint64_t)tf_sign_extend(upop(l), l);
		}
	}
	else
		narrow = spop(arg_wi(l));
	s = st_lddp(SP);

	LOG(("@R6 DoADS(%ld)", l));
	spoilFRA();
	if (psize != 8)
	{
		narrow = arg_f(narrow);
		displacement = (uint64_t)narrow;
	}
	if (s == 0)
	{
		warning(WNULLPA);
	}
	add_displacement(s, displacement);
}

static void subtract_wide(ptr s, ptr t, size width)
{
	uint64_t left = s, right = t;
	int negative = left < right;
	uint64_t magnitude = negative ? right - left : left - right;
	uint64_t sign_bit = UINT64_C(1) << (8 * width - 1);

	/* The negative range includes -2^(n-1); the positive one excludes
	 * +2^(n-1). Check before consuming either pointer. */
	if (magnitude > (negative ? sign_bit : sign_bit - 1))
		trap(EIOVFL);

	dppop();
	dppop();
	if (width == 8)
		upush64(negative ? UINT64_C(0) - magnitude : magnitude);
	else
		/* Subtract one before converting so INT32_MIN's magnitude
		 * never has to fit in a signed long. */
		npush(negative ? -(long)(magnitude - 1) - 1 : (long)magnitude, width);
}

/** SBS w: Subtract pointers in same fragment and push diff as size w integer */
void DoSBS(size l)
{
	ptr t = st_lddp(SP);
	ptr s = st_lddp(SP + psize);
	long w;

	LOG(("@R6 DoSBS(%ld)", l));
	spoilFRA();
	if (psize != 8 || l != 8)
		l = arg_wi(l);
	check_seg(ptr2seg(t), ptr2seg(s), WSEGSBS);
	if (psize == 8)
	{
		subtract_wide(s, t, l);
		return;
	}
	w = sbs(t, s);
	if (must_test && !(IgnMask & BIT(EIOVFL)))
	{
		if (l == 2 && (w < I_MINS2 || w > I_MAXS2))
			trap(EIOVFL);
	}
	dppop();
	dppop();
	npush(w, l);
}
