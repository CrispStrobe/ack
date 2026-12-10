/* Case descriptors too large for mach/i51/be to inline (more than
 * CASE_MAX targets, case.h) are placed in code memory and read with
 * MOVC by .csac and .csbc (libem/case.s): an index table with negative
 * bounds and a gap, a search table with values in several high bytes,
 * hits, misses and the bounds of int. */
#include "test.h"

static int bigsparse(int i)
{
	switch (i)
	{
		case -30000: return 1; case -300: return 2; case -1: return 3;
		case 0: return 4; case 7: return 5; case 255: return 6;
		case 256: return 7; case 1000: return 8; case 2000: return 9;
		case 0x1234: return 10; case 0x4000: return 11; case 0x7000: return 12;
		case 0x7fff: return 13;
		default: return -1;
	}
}

static int bigneg(int i)
{
	switch (i)
	{
		case -7: return 1; case -6: return 2; case -5: return 3;
		case -4: return 4; case -3: return 5; case -2: return 6;
		case 0: return 8; case 1: return 9; case 2: return 10;
		case 3: return 11; case 4: return 12; case 5: return 13;
		case 6: return 14;
		default: return 0;
	}
}

int main(void)
{
	ASSERT(bigsparse(-30000) == 1 && bigsparse(0x7fff) == 13);
	ASSERT(bigsparse(256) == 7 && bigsparse(-32768) == -1);
	ASSERT(bigneg(-7) == 1 && bigneg(-2) == 6 && bigneg(-1) == 0 && bigneg(6) == 14);
	ASSERT(bigneg(-8) == 0 && bigneg(7) == 0 && bigneg(-32768) == 0 && bigneg(0x7fff) == 0);
	finished();
	return 0;
}
