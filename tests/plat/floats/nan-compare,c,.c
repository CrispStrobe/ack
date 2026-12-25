#include "test.h"

/* A NaN is not equal to anything, itself included. */

union bits
{
	double d;
	float f;
	unsigned w[2];
};

int same(double x)
{
	return x == x;
}

int samef(float x)
{
	return x == x;
}

int main(void)
{
	union bits u;
	double d;
	float f;

	u.w[0] = u.w[1] = 0x7FF80000 | 0x7FF8;
	d = u.d;
	ASSERT(d != d);
	ASSERT(!(d == d));
	ASSERT(!same(d));
	ASSERT(d != 1.0);
	ASSERT(1.0 != d);
	ASSERT(same(1.5));

	u.w[0] = 0x7FC00000;
	f = u.f;
	ASSERT(f != f);
	ASSERT(!(f == f));
	ASSERT(!samef(f));
	ASSERT(samef(1.5f));
	finished();
}
