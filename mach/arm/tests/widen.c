/*
 * *p++ and *--p that become a long long: the 68020 stepped the pointer twice,
 * because its code used the operand twice.
 */
#include <stdio.h>

typedef long long L;
typedef unsigned long long U;

static int a[] = { 3, -5, 7, 9 }, b[] = { 2, 4, -6, 8 };

static void show(L x, int i, int j)
{
	printf("%08x%08x %d %d\n", (unsigned)(x >> 32), (unsigned)x, i, j);
}

static void both(int *p, int *q) { L s = (L)*p++ * *q++; show(s, p - a, q - b); }
static void both_unsigned(unsigned *p, unsigned *q)
{
	U s = 1;

	s += (U)*p++ * *q++;
	show(s, (int *)p - a, (int *)q - b);
}
static void left(int *p, int *q) { L s = (L)*p++ * *q; show(s, p - a, q - b); }
static void right(int *p, int *q) { L s = (L)*p * *q++; show(s, p - a, q - b); }
static void before(int *p, int *q) { L s = (L)*--p * *--q; show(s, p - a, q - b); }
static void widen(int *p) { L s = *p++; show(s, p - a, 0); }
static void widen_before(int *p) { L s = *--p; show(s, p - a, 0); }
static void sum(int *p, int *q) { L s = (L)*p++ + *q++; show(s, p - a, q - b); }
static void wide(L *p, L *q) { L *r = p, *t = q; L s = *p++ * *q++; show(s, p - r, q - t); }

static L total(int *p, int *q, int n)
{
	L s = 0;

	while (n-- > 0)
		s += (L)*p++ * *q++;
	return s;
}

int main(void)
{
	static L x[2] = { 3000000000LL, 1 }, y[2] = { -7, 1 };

	both(a, b);
	both_unsigned((unsigned *)a, (unsigned *)b);
	left(a + 1, b);
	right(a, b + 2);
	before(a + 3, b + 3);
	widen(a + 1);
	widen_before(a + 2);
	sum(a + 1, b + 1);
	wide(x, y);
	show(total(a, b, 4), 0, 0);
	return 0;
}
