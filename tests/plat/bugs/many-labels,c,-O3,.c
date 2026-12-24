#include "test.h"

/* The global optimizer stopped at a function with more than 500 labels. */

#define ONE   if (x & 1) x += 3; else x ^= 6;
#define SIX   ONE ONE ONE ONE ONE ONE
#define MANY  SIX SIX SIX SIX SIX SIX SIX

int f(int x)
{
	MANY MANY MANY MANY MANY MANY MANY
	return x;
}

int g(int x)
{
	int i;

	for (i = 0; i < 7 * 7 * 6; i++)
	{
		ONE
	}
	return x;
}

int main(void)
{
	ASSERT(f(1) == g(1));
	ASSERT(f(8) == g(8));
	finished();
}
