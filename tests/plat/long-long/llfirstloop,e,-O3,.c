#include "test.h"

/* ego moves the test of a loop to its end and jumps to it first. The jump was
 * lost if the loop came first in a function with a constant of 8 bytes. */

long long power(long long a, int n)
{
	while (n--)
		a = a * 3;
	return a;
}

void _m_a_i_n(void)
{
	ASSERT(power(1, 0) == 1);
	ASSERT(power(1, 2) == 9);
	ASSERT(power(5, 1) == 15);
	finished();
}
