/* Longs in idata changed by a constant in place (I51-PLAN M3.23):
 * and, or, xor (bytes kept, cleared, set and flipped), plus and minus
 * (low bytes of the constant zero, plus 1, carries through all four),
 * negation, and a logic result used after its store. The values come
 * from another procedure, so that no compiler knows them. */
#include "test.h"

static long a, b;
static unsigned long u;
static long keep;

static void setup(int k)
{
	a = 0x12345678L + k;
	b = 0x00ffffffL + k;
	u = 0xfffffffeUL + k;
}

int main(void)
{
	setup(0);
	a &= 0xff00ff0fL;            /* each statement is on another long: */
	b += 1;                      /* the front end keeps no copy (dup) */
	u += 3;
	a |= 0x00ff0001L;
	b += 0x00020000L;
	u -= 2;
	a ^= 0x80000080L;
	b -= 0x00030000L;
	u &= 0x0000ffffUL;
	ASSERT(a == (long)0x92ff5689UL && b == 0x00ff0000L && u == 0xffffUL);
	b = -b;
	u |= 0x00030000UL;
	ASSERT(b == -0x00ff0000L && u == 0x3ffffUL);
	b -= 70000L;
	u ^= 0x1UL;
	ASSERT(b == -0x00ff0000L - 70000L && u == 0x3fffeUL);
	setup(3);
	keep = (u ^= 0xf0f0f0f0UL);
	ASSERT(keep == (long)0xf0f0f0f1UL && u == 0xf0f0f0f1UL);
	finished();
	return 0;
}
