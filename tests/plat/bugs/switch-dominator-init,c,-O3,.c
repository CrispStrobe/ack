#include "test.h"

/* Branch optimization (bo_switch) folds a single-predecessor switch header
 * block into its predecessor and disconnects the old header.  Dominator links
 * of non-successor blocks (such as the switch merge block and cross-jumped
 * tails) must also be redirected to the combined block, or register allocation
 * emits initialization code into the disconnected dead block. */

static unsigned long acc = 1UL;

static void mix(unsigned long v)
{
	acc = (acc * 33UL + v) & 0xffffffffUL;
}

static unsigned long helper(int x)
{
	return ((unsigned long)x * 7UL + 3UL) & 0xffffffffUL;
}

unsigned long run_switch(int x)
{
	unsigned long a = 0UL;
	int i, j;

	switch (x)
	{
		case 0:
			mix((unsigned long)x + 11UL);
			break;
		case 1:
			a = 22UL;
			break;
		default:
			mix(helper(x));
			break;
	}
	for (i = 0; i < 4; i++)
		for (j = 0; j < 2; j++)
		{
			mix(a + (unsigned long)(i + j));
			mix(a + (unsigned long)(i + 2 - j));
		}
	mix(a + 1UL);
	mix(a + 2UL);
	mix(a + 3UL);
	mix(a + 4UL);
	mix(a + 5UL);
	mix(a + 6UL);
	mix(a + 7UL);
	mix(a + 8UL);
	mix(a + 9UL);
	mix(a + 10UL);
	return acc;
}

int main(void)
{
	/* Each call updates acc, so the order is part of the test. */
	unsigned long r = run_switch(0);
	r ^= run_switch(1);
	r ^= run_switch(2);
	ASSERT(r == 0x854a33bbUL);
	finished();
	return 0;
}
