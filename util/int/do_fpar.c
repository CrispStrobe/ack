/** @file
 *  Sources of the "FLOATING POINT ARITHMETIC" group instructions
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
#include "int_io.h"
#include "warn.h"
#include "switch.h"
#include <string.h>

#ifndef NOFLOAT

#ifdef __STDC__
#include <float.h>
#define MAXDOUBLE DBL_MAX
#else /* not __STDC__ */
#if defined(vax) || defined(pdp) || defined(__vax) || defined(__pdp)
#define MAXDOUBLE 1.701411834604692293e+38
#else
#define MAXDOUBLE 1.7976931348623157e+308
#endif
#endif /* not __STDC__ */
#define SMALL (1.0 / MAXDOUBLE)

static double adf(double, double), sbf(double, double), mlf(double, double), dvf(double, double);
static double floor(double), fabs(double);
static void fef(double, size), fif(double, double, size);

#endif /* NOFLOAT */

void DoADF(size l)
{
	/* ADF w: Floating add (*) */
#ifndef NOFLOAT
	double t = fpop(arg_wf(l));

	LOG(("@F6 DoADF(%ld)", l));
	spoilFRA();
	fpush(adf(fpop(l), t), l);
#else /* NOFLOAT */
	nofloat();
#endif /* NOFLOAT */
}

void DoSBF(size l)
{
	/* SBF w: Floating subtract (*) */
#ifndef NOFLOAT
	double t = fpop(arg_wf(l));

	LOG(("@F6 DoSBF(%ld)", l));
	spoilFRA();
	fpush(sbf(fpop(l), t), l);
#else /* NOFLOAT */
	nofloat();
#endif /* NOFLOAT */
}

void DoMLF(size l)
{
	/* MLF w: Floating multiply (*) */
#ifndef NOFLOAT
	double t = fpop(arg_wf(l));

	LOG(("@F6 DoMLF(%ld)", l));
	spoilFRA();
	fpush(mlf(fpop(l), t), l);
#else /* NOFLOAT */
	nofloat();
#endif /* NOFLOAT */
}

void DoDVF(size l)
{
	/* DVF w: Floating divide (*) */
#ifndef NOFLOAT
	double t = fpop(arg_wf(l));

	LOG(("@F6 DoDVF(%ld)", l));
	spoilFRA();
	fpush(dvf(fpop(l), t), l);
#else /* NOFLOAT */
	nofloat();
#endif /* NOFLOAT */
}

void DoNGF(size l)
{
	/** NGF w: Floating negate (*) */
#ifndef NOFLOAT
	double t = fpop(arg_wf(l));

	LOG(("@F6 DoNGF(%ld)", l));
	spoilFRA();
	fpush(-t, l);
#else /* NOFLOAT */
	nofloat();
#endif /* NOFLOAT */
}

void DoFIF(size l)
{
	/* FIF w: Floating multiply and split integer and fraction part (*) */
#ifndef NOFLOAT
	double t = fpop(arg_wf(l));

	LOG(("@F6 DoFIF(%ld)", l));
	spoilFRA();
	fif(fpop(l), t, l);
#else /* NOFLOAT */
	nofloat();
#endif /* NOFLOAT */
}

void DoFEF(size l)
{
	/* FEF w: Split floating number in exponent and fraction part (*) */
#ifndef NOFLOAT
	LOG(("@F6 DoFEF(%ld)", l));
	spoilFRA();
	fef(fpop(arg_wf(l)), l);
#else /* NOFLOAT */
	nofloat();
#endif /* NOFLOAT */
}

#ifndef NOFLOAT

/* Service routines */

/** Returns "f1" + "f2" */
static double adf(double f1, double f2)
{
	if (must_test && !(IgnMask & BIT(EFOVFL)))
	{
		if (f1 > 0.0 && f2 > 0.0)
		{
			if (MAXDOUBLE - f1 < f2)
			{
				trap(EFOVFL);
				return (0.0);
			}
		}
		else if (f1 < 0.0 && f2 < 0.0)
		{
			if (-(MAXDOUBLE + f1) > f2)
			{
				trap(EFOVFL);
				return (0.0);
			}
		}
	}
	return (f1 + f2);
}

/** Returns "f1" - "f2" */
static double sbf(double f1, double f2)
{
	if (must_test && !(IgnMask & BIT(EFOVFL)))
	{
		if (f2 < 0.0 && f1 > 0.0)
		{
			if (MAXDOUBLE - f1 < -f2)
			{
				trap(EFOVFL);
				return (0.0);
			}
		}
		else if (f2 > 0.0 && f1 < 0.0)
		{
			if (f2 - MAXDOUBLE > f1)
			{
				trap(EFOVFL);
				return (0.0);
			}
		}
	}
	return (f1 - f2);
}

/** Returns "f1" * "f2" */
static double mlf(double f1, double f2)
{
	double ff1 = fabs(f1), ff2 = fabs(f2);

	if (f1 == 0.0 || f2 == 0.0)
		return (0.0);

	if ((ff1 >= 1.0 && ff2 <= 1.0) || (ff2 >= 1.0 && ff1 <= 1.0))
		return (f1 * f2);

	if (must_test && !(IgnMask & BIT(EFUNFL)))
	{
		if (ff1 < 1.0 && ff2 < 1.0)
		{
			if (SMALL / ff1 > ff2)
			{
				trap(EFUNFL);
				return (0.0);
			}
			return (f1 * f2);
		}
	}

	if (must_test && !(IgnMask & BIT(EFOVFL)))
	{
		if (MAXDOUBLE / ff1 < ff2)
		{
			trap(EFOVFL);
			return (0.0);
		}
	}
	return (f1 * f2);
}

/** Returns "f1" / "f2" */
static double dvf(double f1, double f2)
{
	double ff1 = fabs(f1), ff2 = fabs(f2);

	if (f2 == 0.0)
	{
		if (!(IgnMask & BIT(EFDIVZ)))
		{
			trap(EFDIVZ);
		}
		else
			return (0.0);
	}

	if (f1 == 0.0)
		return (0.0);

	if ((ff2 >= 1.0 && ff1 >= 1.0) || (ff1 <= 1.0 && ff2 <= 1.0))
		return (f1 / f2);

	if (must_test && !(IgnMask & BIT(EFUNFL)))
	{
		if (ff2 > 1.0 && ff1 < 1.0)
		{
			if (SMALL / ff2 > ff1)
			{
				trap(EFUNFL);
				return (0.0);
			}
			return (f1 / f2);
		}
	}

	if (must_test && !(IgnMask & BIT(EFOVFL)))
	{
		if (MAXDOUBLE * ff2 < ff1)
		{
			trap(EFOVFL);
			return (0.0);
		}
	}
	return (f1 / f2);
}

static void fif(double f1, double f2, size n)
{
	double f = mlf(f1, f2);
	double fl = floor(fabs(f));

	fpush(fabs(f) - fl, n); /* push fraction */
	fpush((f < 0.0) ? -fl : fl, n); /* push integer-part */
}

static void fef(double f, size n)
{
	long exponent, sign = (long)(f < 0.0);

	if (f == 0.0)
	{
		fpush(f, n);
		wpush(0L);
		return;
	}

	for (f = fabs(f), exponent = 0; f >= 1.0; exponent++)
		f /= 2.0;

	for (; f < 0.5; exponent--)
		f *= 2.0;

	fpush((sign) ? -f : f, n); /* push mantissa */
	wpush(exponent); /* push exponent */
}

/* floating point service routines, to avoid having to use -lm */

static double fabs(double f)
{
	return (f < 0.0 ? -f : f);
}

static double floor(double f)
{
	double res, d;
	int sign = 1;

	/* eliminate the sign */
	if (f < 0)
	{
		sign = -1, f = -f;
	}

	/* get the largest power of 2 <= f */
	d = 1.0;
	while (f - d >= d)
	{
		d *= 2.0;
	}

	/* reconstruct f by deminishing powers of 2 */
	res = 0.0;
	while (d >= 1.0)
	{
		if (res + d <= f)
			res += d;
		d /= 2.0;
	}

	/* undo the sign elimination */
	if (sign == -1)
	{
		res = -res, f = -f;
		if (res > f)
			res -= 1.0;
	}

	return res;
}

/** Convert an EM floating initializer after validating its interchange syntax.
 * Decimal conversion must round the complete value once: accumulating decimal
 * digits with floating arithmetic misrounds values such as 3.375 and DBL_MAX.
 */
double str2double(char* str)
{
	const char* start = str;
	int digits = 0;

	if (*str == '+' || *str == '-')
		str++;
	/* Modern EM producers use these exact tokens for IEEE values. Keep
	 * rejecting other strtod extensions such as hexadecimal or NaN payloads. */
	if (strcmp(str, "inf") == 0 || strcmp(str, "nan") == 0)
	{
		/* Some C libraries discard a NaN's textual sign. Apply the EM
		 * sign explicitly so native and Wasm interchange remains exact. */
		double value = strtod(str, NULL);
		return *start == '-' ? -value : value;
	}

	if (*str == '.')
		warning(WBADFLOAT); /* Historical diagnostic for an omitted integer part. */
	while (*str >= '0' && *str <= '9')
	{
		digits++;
		str++;
	}
	if (*str == '.')
	{
		str++;
		while (*str >= '0' && *str <= '9')
		{
			digits++;
			str++;
		}
	}
	if (!digits)
		goto BadFloat;
	if (*str == 'e' || *str == 'E')
	{
		str++;
		if (*str == '+' || *str == '-')
			str++;
		if (*str < '0' || *str > '9')
			goto BadFloat;
		while (*str >= '0' && *str <= '9')
			str++;
	}
	if (*str)
		goto BadFloat;
	return strtod(start, NULL);

BadFloat:
	fatal("Float garbled in loadfile");
	return 0.0;
}

#else /* NOFLOAT */

void nofloat(void)
{
	fatal("attempt to execute a floating point instruction on an EM machine without FP");
}

#endif /* NOFLOAT */
