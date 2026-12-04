/* Longs in idata changed by a constant in place (I51-PLAN M3.23):
 * and, or, xor (bytes kept, cleared, set and flipped), plus and minus
 * (low bytes of the constant zero, carries through all four), negation,
 * and a logic result used after its store. */
#include "test.h"

static long a, b;
static unsigned long u;
static long keep;

int main(void)
{
	a = 0x12345678L;
	a &= 0xff00ff0fL;
	ASSERT(a == 0x12005608L);
	a |= 0x00ff0001L;
	ASSERT(a == 0x12ff5609L);
	a ^= 0x80000080L;
	ASSERT(a == (long)0x92ff5689UL);

	b = 0x00ffffffL;
	b += 1;
	ASSERT(b == 0x01000000L);
	b += 0x00020000L;
	ASSERT(b == 0x01020000L);
	b -= 0x00030000L;
	ASSERT(b == 0x00ff0000L);
	b = -b;
	ASSERT(b == -0x00ff0000L);
	b -= 70000L;
	ASSERT(b == -0x00ff0000L - 70000L);

	u = 0xfffffffeUL;
	u += 3;
	ASSERT(u == 1);
	keep = (u ^= 0xf0f0f0f0UL);
	ASSERT(keep == (long)0xf0f0f0f1UL && u == 0xf0f0f0f1UL);
	finished();
	return 0;
}
