/* A NaN is not less or greater than anything, itself included: all four
 * comparisons are false, and their negations true. For the platforms with
 * -Vn1 or -Vn2 in CC_ALIGN (descr). mach/arm/tests/nan-order.c includes this. */

#ifdef STANDALONE
#define ASSERT(x) \
	if (!(x)) \
		return __LINE__
#define finished() return 0
#else
#include "test.h"
#endif

union bits
{
	double d;
	float f;
	unsigned w[2];
};

#define ORDER(name, type) \
int name(type x, type y) \
{ \
	int n = 0; \
\
	if (x < y) \
		n |= 1; \
	if (x <= y) \
		n |= 2; \
	if (x > y) \
		n |= 4; \
	if (x >= y) \
		n |= 8; \
	if (!(x < y)) \
		n |= 16; \
	if (!(x > y)) \
		n |= 32; \
	n |= (x < y) << 6 | (x <= y) << 7 | (x > y) << 8 | (x >= y) << 9; \
	while (x > y || y >= x) \
		return n | 1024; \
	return x <= y && y > x ? n | 2048 : n; \
}

ORDER(order, double)
ORDER(orderf, float)

int main(void)
{
	union bits u;
	double d;
	float f;

	u.w[0] = u.w[1] = 0x7FF80000 | 0x7FF8;
	d = u.d;
	ASSERT(order(d, 1.0) == 48);
	ASSERT(order(-1.0, d) == 48);
	ASSERT(order(d, d) == 48);
	ASSERT(order(1.0, 2.0) == (1 | 2 | 32 | 64 | 128 | 1024));
	ASSERT(order(2.0, -1.0) == (4 | 8 | 16 | 256 | 512 | 1024));
	ASSERT(order(2.0, 2.0) == (2 | 8 | 16 | 32 | 128 | 512 | 1024));

	u.w[0] = 0x7FC00000;
	f = u.f;
	ASSERT(orderf(f, 1.0f) == 48);
	ASSERT(orderf(-1.0f, f) == 48);
	ASSERT(orderf(f, f) == 48);
	ASSERT(orderf(1.0f, 2.0f) == (1 | 2 | 32 | 64 | 128 | 1024));
	ASSERT(orderf(2.0f, -1.0f) == (4 | 8 | 16 | 256 | 512 | 1024));
	ASSERT(orderf(2.0f, 2.0f) == (2 | 8 | 16 | 32 | 128 | 512 | 1024));
	finished();
}
