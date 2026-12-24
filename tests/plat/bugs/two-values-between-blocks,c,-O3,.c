#include "test.h"

/* A condition with two equal results leaves two blocks that follow each other
 * with two values on the stack between them. mcg took the first value for both. */

int g[8] = {1, 2, 3, 4, 5, 6, 7, 8};
int z = 0;
int k = 3;

int minus(int i, int x)
{
	g[i & 7] = (g[(i + 1) & 7] - k) * (x ? 1 : 1);
	return g[i & 7] - ((x && z) ? g[2] : g[2]);
}

int shift(int i, int x)
{
	int r = g[1] - (g[i & 7] << (x == 0 ? 0 : 0));

	g[(i + 3) & 7] -= (g[i & 7] - (z != 0 ? k : k));
	return r;
}

int main(void)
{
	ASSERT(minus(0, 0) == -4);
	ASSERT(g[0] == -1);
	ASSERT(shift(0, 0) == 3);
	ASSERT(g[3] == 8);
	ASSERT(minus(2, 1) == 0);
	ASSERT(shift(5, 1) == -4);
	finished();
	return 0;
}
