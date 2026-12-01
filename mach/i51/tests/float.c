/* Floating point on the i51 platforms (I51-PLAN M3.10): IEEE-754
 * binary32, round to nearest even, denormals flushed to zero. Results
 * are checked bit for bit; the operands come from globals so that the
 * compiler cannot fold them. */
#include <math.h>
#include "test.h"

typedef union { float f; uint32_t u; } fu;

static uint32_t bits(float f)
{
	fu x;
	x.f = f;
	return x.u;
}

static float flt(uint32_t u)
{
	fu x;
	x.u = u;
	return x.f;
}

#define CHECK(e, u) ASSERT(bits(e) == (u))
#define isnan(f) ((bits(f) & 0x7FFFFFFFUL) > 0x7F800000UL)

float one = 1.0f, two = 2.0f, three = 3.0f, ten = 10.0f, four = 4.0f;
float tenth = 0.1f, fifth = 0.2f, big = 3e38f, tiny = 1e-30f;
float p24 = 16777216.0f, zero = 0.0f;
double dval = 2.5;
long lv;
unsigned long ulv;
int iv;
unsigned uv;

int main(void)
{
	float x, y;
	int e;

	/* arithmetic */
	CHECK(one + two, 0x40400000UL);
	CHECK(tenth + fifth, 0x3E99999AUL);
	CHECK(p24 + one, 0x4B800000UL);            /* tie: to even */
	CHECK(p24 + three, 0x4B800002UL);          /* tie: to even, up */
	CHECK(one + flt(0x33800000UL), 0x3F800000UL); /* 1 + 2^-24 */
	CHECK(one + flt(0x34400000UL), 0x3F800002UL); /* 1 + 3*2^-24 */
	CHECK(one - one, 0x00000000UL);            /* +0 */
	CHECK(flt(0x3FC00000UL) - two, 0xBF000000UL);
	CHECK(tenth * tenth, 0x3C23D70BUL);
	CHECK(flt(0x3F800001UL) * flt(0x3F800001UL), 0x3F800002UL);
	CHECK(flt(0x3F800001UL) * flt(0x4B7FFFFFUL), 0x4B800000UL);
	CHECK(one / three, 0x3EAAAAABUL);
	CHECK(two / three, 0x3F2AAAABUL);
	CHECK(ten / four, 0x40200000UL);
	CHECK(-tenth, 0xBDCCCCCDUL);
	CHECK(dval * dval, 0x40C80000UL);          /* double is binary32 too */
	ASSERT(sizeof(double) == 4);

	/* zeros, overflow, underflow, infinities, NaN */
	CHECK(-zero, 0x80000000UL);
	CHECK(-zero - zero, 0x80000000UL);
	CHECK(-zero + zero, 0x00000000UL);
	CHECK(big * ten, 0x7F800000UL);
	CHECK(-big * ten, 0xFF800000UL);
	CHECK(big + big, 0x7F800000UL);
	CHECK(tiny * tiny, 0x00000000UL);          /* flushed to zero */
	CHECK(-tiny * tiny, 0x80000000UL);
	CHECK(one / zero, 0x7F800000UL);
	CHECK(one / -zero, 0xFF800000UL);
	x = one / zero;
	CHECK(x + one, 0x7F800000UL);
	CHECK(one / x, 0x00000000UL);
	y = x - x;                                 /* inf - inf */
	ASSERT(isnan(y));
	ASSERT(isnan(zero / zero));
	ASSERT(isnan(x * zero));
	ASSERT(isnan(y + one));
	ASSERT(y != y);
	ASSERT(!(y < one));
	ASSERT(!(y == y));

	/* comparisons */
	ASSERT(one < two);
	ASSERT(-two < -one);
	ASSERT(-one < one);
	ASSERT(!(two < one));
	ASSERT(one <= one);
	ASSERT(zero == -zero);
	ASSERT(!(zero < -zero));
	ASSERT(x > big);
	ASSERT(-x < -big);
	ASSERT(tenth != fifth);
	ASSERT(tenth + tenth == fifth);
	ASSERT(tenth >= tenth);

	/* integer to float */
	lv = 16777217L;
	CHECK((float)lv, 0x4B800000UL);            /* tie: to even */
	lv = 16777219L;
	CHECK((float)lv, 0x4B800002UL);
	lv = -2147483647L - 1;
	CHECK((float)lv, 0xCF000000UL);
	lv = 0;
	CHECK((float)lv, 0x00000000UL);
	lv = -1;
	CHECK((float)lv, 0xBF800000UL);
	ulv = 0xFFFFFFFFUL;
	CHECK((float)ulv, 0x4F800000UL);           /* rounds up to 2^32 */
	ulv = 0x80000001UL;
	CHECK((float)ulv, 0x4F000000UL);
	iv = -32768;
	CHECK((float)iv, 0xC7000000UL);
	iv = 12345;
	CHECK((float)iv, 0x4640E400UL);
	uv = 65535U;
	CHECK((float)uv, 0x477FFF00UL);

	/* float to integer: truncation */
	x = flt(0xBFC00000UL);                     /* -1.5 */
	ASSERT((long)x == -1);
	ASSERT((int)x == -1);
	x = 32767.9f;
	ASSERT((int)x == 32767);
	x = -32768.0f;
	ASSERT((int)x == -32768);
	x = 65535.0f;
	ASSERT((unsigned)x == 65535U);
	x = 4294967040.0f;
	ASSERT((unsigned long)x == 4294967040UL);
	x = -2147483648.0f;
	ASSERT((long)x == -2147483647L - 1);
	x = 2147483520.0f;
	ASSERT((long)x == 2147483520L);
	x = 0.999999f;
	ASSERT((long)x == 0);
	x = -zero;
	ASSERT((long)x == 0);
	x = 123456.75f;
	ASSERT((long)x == 123456L);

	/* fif / fef through modf / frexp, and ldexp */
	x = modf(3.75, &y);
	CHECK(x, 0x3F400000UL);
	CHECK(y, 0x40400000UL);
	x = modf(-2.5, &y);
	CHECK(x, 0xBF000000UL);
	CHECK(y, 0xC0000000UL);
	x = modf(0.25, &y);
	CHECK(x, 0x3E800000UL);
	CHECK(y, 0x00000000UL);
	x = modf(16777215.0, &y);
	CHECK(x, 0x00000000UL);
	CHECK(y, 0x4B7FFFFFUL);
	x = frexp(8.0, &e);
	CHECK(x, 0x3F000000UL);
	ASSERT(e == 4);
	x = frexp(-3.0, &e);
	CHECK(x, 0xBF400000UL);
	ASSERT(e == 2);
	x = frexp(tenth, &e);
	CHECK(x, 0x3F4CCCCDUL);
	ASSERT(e == -3);
	x = frexp(zero, &e);
	CHECK(x, 0x00000000UL);
	ASSERT(e == 0);
	CHECK(ldexp(one, 10), 0x44800000UL);
	CHECK(ldexp(three, -2), 0x3F400000UL);
	CHECK(floor(-tenth), 0xBF800000UL);
	CHECK(ceil(tenth), 0x3F800000UL);
	CHECK(fabs(-ten), 0x41200000UL);

	finished();
	return 0;
}
