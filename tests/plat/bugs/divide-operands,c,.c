#include "test.h"

/* The 6800 has its own code for a division of a local, a global and a
 * constant in each order; several of them divided the wrong way round or
 * read the wrong word. */

int gi = 7;
int gj = -300;
unsigned gu = 9;
unsigned gv = 40000;
unsigned pair[2] = { 6, 45000 };

void signed_locals(int a, int b)
{
	int x = a;
	int y = b;

	ASSERT((1000 / x) == 76);
	ASSERT((x / 5) == 2);
	ASSERT((y / x) == -23);
	ASSERT((y / gi) == -42);
	ASSERT((gj / x) == -23);
	ASSERT((1000 / gi) == 142);
	ASSERT((gj / gi) == -42);
	ASSERT((gj / 7) == -42);
}

void unsigned_locals(unsigned a, unsigned b)
{
	unsigned x = a;
	unsigned y = b;
	unsigned d[2];

	d[0] = 11;
	d[1] = 50000;
	ASSERT((50000 / x) == 3846);
	ASSERT((y / 5) == 8000);
	ASSERT((y / x) == 3076);
	ASSERT((y / gu) == 4444);
	ASSERT((gv / x) == 3076);
	ASSERT((50000 / gu) == 5555);
	ASSERT((gv / gu) == 4444);
	ASSERT((d[1] / d[0]) == 4545);
	ASSERT((pair[1] / pair[0]) == 7500);
}

int main(void)
{
	signed_locals(13, -300);
	unsigned_locals(13, 40000);
	finished();
}
