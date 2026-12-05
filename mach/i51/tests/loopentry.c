/* A branch can enter a rotated loop below its signed comparison. The
 * comparison must set up B on the first back edge as well as on normal
 * entry. B is a scratch register on all five i51 targets. */
#include "test.h"
#include "part.h"

static int count(int first, int limit, int enter_body)
{
	int i = first;
	int hits = 0;

	if (enter_body)
	{
		B = 0;
		goto advance;
	}
	while (i < limit)
	{
		++hits;
advance:
		++i;
	}
	return hits;
}

int main(void)
{
	ASSERT(count(0, 3, 0) == 3);
	ASSERT(count(0, 3, 1) == 2);
	ASSERT(count(-258, -255, 0) == 3);
	ASSERT(count(-258, -255, 1) == 2);
	ASSERT(count(3, 3, 0) == 0);
	ASSERT(count(3, 3, 1) == 0);
	finished();
	return 0;
}
