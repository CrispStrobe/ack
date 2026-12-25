#include "test.h"

/* A function result (a double in r2 and r3) is in the way of an int argument
 * of a conversion.  The int and the pair change places: a code generator that
 * swaps r2 and r4 must not then copy the pair from the old r2. */

union bits
{
	double d;
	unsigned w[2];
};

float three = 3.0f;
unsigned seen[8];
int count;

double same(double x)
{
	return x;
}

void keep(double x)
{
	union bits u;

	u.d = x;
	seen[count++] = u.w[0];
	seen[count++] = u.w[1];
}

void convert(double a, int i)
{
	register double b = a, c = 1;

	c = same(1);
	b = same(((double)three + (double)(unsigned)(i & 0xFFFF)) - ((-c) * 1));
	keep(b);
	keep(c);
}

int main(void)
{
	union bits u;

	convert(1.5, 2);
	u.d = 6.0;
	ASSERT(seen[0] == u.w[0]);
	ASSERT(seen[1] == u.w[1]);
	u.d = 1.0;
	ASSERT(seen[2] == u.w[0]);
	ASSERT(seen[3] == u.w[1]);
	finished();
}
