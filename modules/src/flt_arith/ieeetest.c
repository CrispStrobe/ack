/*
 * flt_add, flt_sub, flt_mul and flt_div followed by flt_rnd must give what
 * IEEE arithmetic gives: checked against the host's double and float on
 * random operands, subnormal results and exact ties included. The host
 * reference must evaluate float/double at their nominal precision.
 *
 *	ieeetest [count]
 */

#include <math.h>
#include <limits.h>
#include <float.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "flt_arith.h"

static uint64_t state = 0x2545F4914F6CDD1DULL;

static uint64_t rnd(void)
{
	/* xorshift64*: the same numbers on every host */
	state ^= state >> 12;
	state ^= state << 25;
	state ^= state >> 27;
	return state * 0x2545F4914F6CDD1DULL;
}

static void d2flt(double d, flt_arith* e)
{
	int exp, sign = !!signbit(d);
	double f;
	uint64_t m;

	if (isnan(d)) { flt_setnan(e, sign); return; }
	if (isinf(d)) { flt_setinf(e, sign); return; }
	if (d == 0) { flt_setzero(e, sign); return; }
	f = frexp(fabs(d), &exp); /* d = f * 2^exp, f in [0.5, 1) */
	m = (uint64_t)ldexp(f, 64);
	e->flt_sign = sign;
	e->flt_exp = exp - 1;
	e->flt_mantissa.flt_h_32 = (uint32_t)(m >> 32);
	e->flt_mantissa.flt_l_32 = (uint32_t)m;
}

static double flt2d(flt_arith* e)
{
	uint64_t m;
	double d;

	if (flt_isnan(e)) return e->flt_sign ? -NAN : NAN;
	if (flt_isinf(e)) return e->flt_sign ? -INFINITY : INFINITY;
	m = ((uint64_t)e->flt_mantissa.flt_h_32 << 32) | e->flt_mantissa.flt_l_32;
	d = ldexp((double)m, e->flt_exp - 63);
	return e->flt_sign ? -d : d;
}

static int same(double want, double got)
{
	if (isnan(want)) return isnan(got);
	return want == got && (want != 0 || !!signbit(want) == !!signbit(got));
}

static void operate(char op, flt_arith *a, flt_arith *b, flt_arith *r)
{
	switch (op)
	{
		case '+': flt_add(a, b, r); break;
		case '-': flt_sub(a, b, r); break;
		case '*': flt_mul(a, b, r); break;
		default: flt_div(a, b, r); break;
	}
}

/* A random double with an exponent in [-emax, emax]; bits mantissa bits. */
static double randnum(int emax, int bits)
{
	uint64_t m = rnd() >> (64 - bits) | (uint64_t)1 << (bits - 1);
	double d = ldexp((double)m, (int)(rnd() % (2 * emax + 1)) - emax - bits + 1);

	return (rnd() & 1) ? -d : d;
}

static long checked, failures;

/* These conversions are also used while folding C constants. Exercise the
 * full host arith width: a uint32_t high word shifted before widening used
 * to silently discard every bit above bit 31 on 64-bit hosts. */
static void check_conversions(void)
{
	static const long values[] = { 0, 1, -1, LONG_MAX, LONG_MIN };
	static const unsigned long uvalues[] = { 0, 1, ULONG_MAX, ULONG_MAX / 2 + 1 };
	unsigned int i;
	flt_arith e;
	long got;

	for (i = 0; i < sizeof(values) / sizeof(values[0]); i++)
	{
		flt_status = FLT_OVFL;
		flt_arith2flt(values[i], &e, 0);
		checked++;
		if (flt_status)
			failures++;
		got = flt_flt2arith(&e, 0);
		checked++;
		if (flt_status || got != values[i])
		{
			printf("signed conversion: want %ld, got %ld, status %d\n",
			    values[i], got, flt_status);
			failures++;
		}
	}
	for (i = 0; i < sizeof(uvalues) / sizeof(uvalues[0]); i++)
	{
		flt_arith2flt((long)uvalues[i], &e, 1);
		got = flt_flt2arith(&e, 1);
		checked++;
		if (flt_status || (unsigned long)got != uvalues[i])
		{
			printf("unsigned conversion: want %lu, got %lu, status %d\n",
			    uvalues[i], (unsigned long)got, flt_status);
			failures++;
		}
	}
	d2flt(-0.75, &e);
	got = flt_flt2arith(&e, 0);
	checked++;
	if (got || flt_status)
		failures++;
	d2flt(-0.75, &e);
	got = flt_flt2arith(&e, 1);
	checked++;
	if (got || flt_status)
		failures++;
	/* The sign bit of zero is not an unsigned-conversion underflow. */
	d2flt(-0.0, &e);
	got = flt_flt2arith(&e, 1);
	checked++;
	if (got || flt_status || !e.flt_sign)
		failures++;
}

static void check(int isfloat, char op, double a, double b, int aliases)
{
	volatile double dwant;
	volatile float fwant;
	double want, got;
	flt_arith e1, e2, r, *result;
	int mode, status, expected_status = 0;

	if (isfloat)
	{
		volatile float fa = (float)a, fb = (float)b;

		a = fa;
		b = fb;
		switch (op)
		{
			case '+': fwant = fa + fb; break;
			case '-': fwant = fa - fb; break;
			case '*': fwant = fa * fb; break;
			default: fwant = fa / fb; break;
		}
		want = fwant;
	}
	else
	{
		switch (op)
		{
			case '+': dwant = a + b; break;
			case '-': dwant = a - b; break;
			case '*': dwant = a * b; break;
			default: dwant = a / b; break;
		}
		want = dwant;
	}
	if (!isnan(a) && !isnan(b)) {
		if (isnan(want)) expected_status = FLT_INVALID;
		else if (op == '/' && isfinite(a) && a != 0 && b == 0)
			expected_status = FLT_DIV0;
	}
	for (mode = 0; mode <= (aliases ? 2 : 0); mode++) {
		d2flt(a, &e1);
		d2flt(b, &e2);
		result = mode == 1 ? &e1 : mode == 2 ? &e2 : &r;
		operate(op, &e1, &e2, result);
		status = flt_status;
		if (isfloat)
			flt_rnd(result, 24, -126);
		else
			flt_rnd(result, 53, -1022);
		/* The frontend applies the target's upper exponent bound after
		 * target-precision rounding, before any subsequent operation. */
		if (flt_isfinite(result) && result->flt_exp > (isfloat ? 127 : 1023))
			flt_setinf(result, result->flt_sign);
		got = flt2d(result);
		checked++;
		if (!same(want, got) || status != expected_status)
		{
			if (failures++ < 10)
				printf("%s %a %c %a (alias %d): want %a/%d, got %a/%d\n",
				    isfloat ? "float" : "double", a, op, b, mode,
				    want, expected_status, got, status);
		}
	}
}

static void expect(const char *name, int pass)
{
	checked++;
	if (!pass && failures++ < 10) printf("special control failed: %s\n", name);
}

static int identical(const flt_arith *a, const flt_arith *b)
{
	return a->flt_sign == b->flt_sign && a->flt_exp == b->flt_exp &&
	    a->flt_mantissa.flt_h_32 == b->flt_mantissa.flt_h_32 &&
	    a->flt_mantissa.flt_l_32 == b->flt_mantissa.flt_l_32;
}

static void check_reference(void)
{
	/* Exact rational evaluation proves these results. On x87, rounding
	 * first to its 64-bit significand and then storing to binary64 gives
	 * the adjacent even result instead. A volatile store alone therefore
	 * does not make extended evaluation a valid binary64 reference.
	 */
	volatile double a = 0x1.c02b2e8fe7066p+159;
	volatile double b = 0x1.b7c4a38810ac3p+244;
	volatile double reference;
	flt_arith left, right, result;

	reference = a * b;
	d2flt(a, &left);
	d2flt(b, &right);
	flt_mul(&left, &right, &result);
	flt_rnd(&result, 53, -1022);
	expect("exact multiplication reference without double rounding",
	    reference == 0x1.80f126190f0fbp+404 &&
	    flt2d(&result) == 0x1.80f126190f0fbp+404);

	a = -0x1.49a254d07a709p-1020;
	b = 0x1.184874988c908p-1021;
	reference = a / b;
	d2flt(a, &left);
	d2flt(b, &right);
	flt_div(&left, &right, &result);
	flt_rnd(&result, 53, -1022);
	expect("exact division reference without double rounding",
	    reference == -0x1.2d134edd626edp+1 &&
	    flt2d(&result) == -0x1.2d134edd626edp+1);
}

static void check_specials(void)
{
	static const double values[] = {
		-NAN, -INFINITY, -DBL_MAX, -1.5, -1.0, -0.75, -DBL_MIN, -0.0,
		0.0, DBL_MIN, 0.75, 1.0, 1.5, DBL_MAX, INFINITY, NAN
	};
	static const char ops[] = "+-*/";
	static const char *tokens[] = {
		"inf", "-inf", "nan", "-nan", "0.0", "-0.0", " +inf ", " \t-nan\n"
	};
	static const char *printed[] = {
		"inf", "-inf", "nan", "-nan", "0.0", "-0.0", "inf", "-nan"
	};
	static const char *invalid[] = {
		"INF", "NaN", "infinity", "nan(0)", "infjunk", "--inf", "nan+", "-infinity"
	};
	unsigned int i, j;
	int k, isfloat, uns, order, expected;
	flt_arith a, b, r, ipart, fpart, original, high, low;
	double integral, fraction;
	char buf[FLT_STRLEN];

	for (i = 0; i < sizeof(values) / sizeof(values[0]); i++) {
		for (j = 0; j < sizeof(values) / sizeof(values[0]); j++) {
			for (isfloat = 0; isfloat <= 1; isfloat++)
				for (k = 0; k < 4; k++)
					check(isfloat, ops[k], values[i], values[j], 1);
			d2flt(values[i], &a);
			d2flt(values[j], &b);
			expected = isnan(values[i]) || isnan(values[j]) ? FLT_UNORDERED :
			    values[i] < values[j] ? -1 : values[i] > values[j] ? 1 : 0;
			flt_status = FLT_INVALID;
			order = flt_cmp(&a, &b);
			expect("comparison including unordered and signed zero", order == expected && !flt_status);
		}
		d2flt(values[i], &a);
		original = a;
		flt_umin(&a);
		expect("unary minus sign including NaN", a.flt_sign == !original.flt_sign &&
		    same(-values[i], flt2d(&a)) && !flt_status);
		flt_rnd(&a, 24, -126);
		if (!isfinite(values[i]))
			expect("rounding preserves specials", !flt_isfinite(&a) && !flt_status);
		fraction = modf(values[i], &integral);
		for (k = 0; k < 3; k++) {
			a = original;
			flt_status = FLT_INVALID;
			flt_modf(&a, k == 1 ? &a : &ipart, k == 2 ? &a : &fpart);
			expect("modf signs, specials and input alias", !flt_status &&
			    same(integral, flt2d(k == 1 ? &a : &ipart)) &&
			    same(fraction, flt2d(k == 2 ? &a : &fpart)));
		}
		for (k = 0; k < 4; k++) {
			a = original;
			b = original;
			operate(ops[k], &a, &b, &r);
			a = original;
			operate(ops[k], &a, &a, &a);
			expect("identical input and result alias", identical(&a, &r));
		}
		if (!isfinite(values[i])) {
			for (uns = 0; uns <= 1; uns++) {
				a = original;
				expect("nonfinite integer conversion", flt_flt2arith(&a, uns) == 0 &&
				    flt_status == FLT_INVALID && identical(&a, &original));
			}
		}
	}
	for (i = 0; i < sizeof(tokens) / sizeof(tokens[0]); i++) {
		flt_str2flt(tokens[i], &a);
		expect("special/zero token parsed", !flt_status);
		original = a;
		flt_flt2str(&a, buf, sizeof(buf));
		expect("special/zero token printed", !flt_status && !strcmp(buf, printed[i]));
		flt_str2flt(buf, &b);
		expect("special/zero text roundtrip", !flt_status && identical(&a, &b));
		buf[0] = '?';
		flt_flt2str(&a, buf, (int)strlen(printed[i]));
		expect("short formatting buffer untouched", flt_status == FLT_BTSM && buf[0] == '?');
		flt_flt2str(&a, buf, (int)strlen(printed[i]) + 1);
		expect("exact formatting buffer", !flt_status && !strcmp(buf, printed[i]) && identical(&a, &original));
	}
	for (i = 0; i < sizeof(invalid) / sizeof(invalid[0]); i++) {
		flt_str2flt(invalid[i], &a);
		expect("invalid special spelling rejected", flt_status == FLT_NOFLT);
	}
	/* Exercise both exponent extremes without a host floating oracle.
	 * Range checks must precede conversion of an intermediate to short. */
	d2flt(1.0, &high);
	high.flt_exp = 16383;
	low = high;
	low.flt_exp = -16383;
	low.flt_sign = 1;
	flt_mul(&high, &high, &r);
	expect("maximum exponent product", flt_isinf(&r) && !r.flt_sign && flt_status == FLT_OVFL);
	flt_mul(&low, &low, &r);
	expect("minimum exponent product", flt_iszero(&r) && !r.flt_sign && flt_status == FLT_UNFL);
	flt_div(&high, &low, &r);
	expect("maximum exponent quotient", flt_isinf(&r) && r.flt_sign && flt_status == FLT_OVFL);
	flt_div(&low, &high, &r);
	expect("minimum exponent quotient", flt_iszero(&r) && r.flt_sign && flt_status == FLT_UNFL);
	r = high;
	r.flt_sign = 1;
	r.flt_mantissa.flt_h_32 = r.flt_mantissa.flt_l_32 = 0xffffffff;
	flt_rnd(&r, 53, -1022);
	expect("rounding carry crosses internal limit", flt_isinf(&r) && r.flt_sign && flt_status == FLT_OVFL);
	flt_str2flt("-1e-999999999999999999999", &r);
	expect("decimal internal underflow sign", flt_iszero(&r) && r.flt_sign && flt_status == FLT_UNFL);
	flt_str2flt("-1e999999999999999999999", &r);
	expect("decimal internal overflow sign", flt_isinf(&r) && r.flt_sign && flt_status == FLT_OVFL);
}

int main(int argc, char* argv[])
{
	long count = argc > 1 ? atol(argv[1]) : 200000;
	static const char ops[] = "+-*/";
	long i;
	int k, isfloat;

	if (argc > 2 && atoi(argv[2]) && atoi(argv[2]) != (int)(sizeof(long) * 8))
	{
		fprintf(stderr, "unexpected native long width: %u bits\n", (unsigned)(sizeof(long) * 8));
		return 2;
	}
	printf("native long width: %u bits\n", (unsigned)(sizeof(long) * 8));
	printf("native arithmetic reference: FLT_EVAL_METHOD=%d\n", FLT_EVAL_METHOD);
	if (FLT_EVAL_METHOD != 0)
	{
		fprintf(stderr, "IEEE reference requires nominal float/double evaluation; "
		    "extended evaluation can double-round even with volatile stores. "
		    "On x86 GCC, compile this test with -msse2 -mfpmath=sse.\n");
		return 2;
	}
	check_reference();
	check_conversions();
	check_specials();

	for (i = 0; i < count; i++)
	{
		for (isfloat = 0; isfloat <= 1; isfloat++)
		{
			int emax = isfloat ? 127 : 1023;
			int bits = isfloat ? 24 : 53;
			double a, b;

			for (k = 0; k < 4; k++)
			{
				switch (rnd() % 5)
				{
					case 0: /* any magnitudes */
						a = randnum(emax, bits);
						b = randnum(emax, bits);
						break;
					case 1: /* close magnitudes: cancellation, carries */
						a = randnum(4, bits);
						b = randnum(4, bits);
						break;
					case 2: /* short mantissas: exact results and ties */
						a = randnum(emax / 8, 1 + (int)(rnd() % 12));
						b = randnum(emax / 8, 1 + (int)(rnd() % 12));
						break;
					case 3: /* a tiny, b near 1: subnormal products */
						a = ldexp(randnum(0, bits), -(emax - 1) + (int)(rnd() % 8));
						b = ldexp(randnum(0, bits), -(int)(rnd() % (bits + 4)));
						break;
					default: /* both tiny: subnormal sums */
						a = ldexp(randnum(0, bits), -(emax - 1) + (int)(rnd() % 4));
						b = ldexp(randnum(0, bits), -(emax - 1) + (int)(rnd() % 4));
						break;
				}
				check(isfloat, ops[k], a, b, 0);
			}
		}
	}
	if (failures)
	{
		printf("@@FAIL flt_arith: %ld of %ld results not as in IEEE arithmetic\n",
		    failures, checked);
		return 1;
	}
	printf("flt_arith: %ld results as in IEEE arithmetic\n", checked);
	return 0;
}
