/* Code paths of I51-PLAN M3.25 in mach/i51/be. A rotated loop whose
 * signed test reads the limit's high byte into B sets B up once, before
 * the loop, when only the loop's own lines name its labels: here with
 * branches inside the body, and not with a multiply (which writes B) or
 * a jump into the body from outside (loopentry.c). A leaf whose EM stack
 * is provably back at its entry depth at every ret does not save and
 * restore the EM SP: leaves with switches, long and float arithmetic and
 * several returns, called many times, must leave the EM stack where it
 * was. */
#include "test.h"

static int hits;

/* the limit's high byte into B once; ifs inside the body */
static int count(int first, int limit)
{
	int i, odd = 0;
	for (i = first; i < limit; i++)
	{
		if (i & 1)
			odd++;
		else if (i == 0)
			odd += 100;
	}
	return odd;
}

/* the body multiplies (MUL AB writes B): the test keeps its setup */
static int squares(int first, int limit)
{
	int i;
	unsigned char s = 0;
	for (i = first; i < limit; i++)
		s += (unsigned char)i * (unsigned char)i;
	return s;
}

/* leaves without the EM SP saved: a switch, several returns */
static int pick(int k)
{
	switch (k)
	{
		case 0: return 7;
		case 1: return -3;
		case 2: return 11;
		case 5: return 40;
	}
	if (k < 0)
		return -1;
	return 0;
}

static long mix(long a, int b)
{
	if (b == 0)
		return a;
	return a + a + a - b;
}

static float half(float f)
{
	return f * 0.5f;
}

int main(void)
{
	int i, sum = 0;
	long l = 0;
	float f = 1024.0f;

	ASSERT(count(0, 7) == 103 && count(-5, -1) == 2 && count(3, 3) == 0);
	ASSERT(count(-300, -296) == 2 && count(250, 260) == 5);
	ASSERT(squares(0, 4) == 14 && squares(-2, 2) == 6 && squares(5, 5) == 0);

	for (i = 0; i < 200; i++)
	{
		sum += pick(i & 7) + pick(-i);
		l = mix(l, i & 3) & 0xffffL;
		if ((i & 7) == 0)
			f = half(f);
	}
	ASSERT(sum == 25 * (7 - 3 + 11 + 40) + 7 - 199);
	ASSERT(l == 20424L);
	ASSERT(f == 1024.0f / 33554432.0f);
	finished();
	return 0;
}
