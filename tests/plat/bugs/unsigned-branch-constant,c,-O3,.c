#include "test.h"

/* The PowerPC compares an unsigned number with a constant of 16 bits that it
 * extends with zeros. A branch used that instruction for small negative
 * constants too, so it compared with 65442 instead of 4294967202. */

unsigned long big = (unsigned long)-94;

int less(unsigned long v)
{
	if (v < (unsigned long)-94)
		return 1;
	return 0;
}

int greater(unsigned long v)
{
	if ((unsigned long)-94 < v)
		return 1;
	return 0;
}

int equal(unsigned long v)
{
	if (v == (unsigned long)-94)
		return 1;
	return 0;
}

int middle(unsigned long v)
{
	if (v < 40000ul)
		return 1;
	return 0;
}

int atmost(unsigned long v)
{
	if (v <= (unsigned long)-1)
		return 1;
	return 0;
}

int main(void)
{
	ASSERT(less(70000ul) == 1);
	ASSERT(less(big) == 0);
	ASSERT(less(big + 1) == 0);
	ASSERT(greater(70000ul) == 0);
	ASSERT(greater(big) == 0);
	ASSERT(greater(big + 1) == 1);
	ASSERT(equal(big) == 1);
	ASSERT(equal(65442ul) == 0);
	ASSERT(middle(39999ul) == 1);
	ASSERT(middle(40000ul) == 0);
	ASSERT(middle(big) == 0);
	ASSERT(atmost(0ul) == 1);
	ASSERT(atmost(big) == 1);
	finished();
}
