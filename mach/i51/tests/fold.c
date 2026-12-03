/* Constant folding (I51-PLAN M3.15): with -O3 ego propagates these
 * locals' values into the expressions and mach/i51/be folds what is
 * left; each result must be what the runtime computes -- words wrap at
 * 16 bits, longs at 32, conversions truncate or extend, signed shifts
 * keep the sign, a branch on a known value goes one way.
 * i51-suite flags: -O3 */
#include "test.h"

static int zero(void) { return 0; }
static long big(void) { return 70000L; }

int main(void)
{
	int i = -7, j = 3;
	unsigned int u = 65000u, v = 1000u;
	short s = -300;
	long l = 100000L, k = -3L;
	unsigned long ul = 0xfffffff0UL;

	if (i * j != -21 || i / j != -2 || i % j != -1)
		fail(1);
	if (u + v != 464u || v - u != 1536u || u * 3u != 63928u)
		fail(2);
	if (u / v != 65u || u % v != 0u || (u >> 3) != 8125u || (i >> 1) != -4)
		fail(3);
	if ((v << 7) != 62464u || (unsigned char)u != 232 || (signed char)u != -24)
		fail(4);
	if ((long)s != -300L || (unsigned int)s != 65236u || (int)(signed char)s != -44)
		fail(5);
	if (l * k != -300000L || l + ul != 99984UL || (ul >> 4) != 0x0fffffffUL)
		fail(6);
	if ((int)l != -31072 || (l << 12) != 409600000L || (k >> 1) != -2L)
		fail(7);
	if ((i & 0xff) != 249 || (i | 16) != -7 || (i ^ j) != -6 || ~j != -4 || -i != 7)
		fail(8);
	if (zero() || big() != 70000L || l <= big())
		fail(9);
	if (u < v || i > j || ul < (unsigned long)l || k > 0)
		fail(10);
	if (l / k != -33333L || l % k != 1L || (k - 4) / 2 != -3L || -l % 7 != -5L
	    || -i / j != 2 || i % -j != -1)
		fail(11);
	finished();
	return 0;
}
