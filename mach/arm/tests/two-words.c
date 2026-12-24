/* Values of two words, constants inside a function, arguments that follow each
 * other, and local labels, for mach/arm/top/function.c */
#include <stdio.h>
#include <stdlib.h>

static long long table[4] = { 15, -225, 10000000000LL, 1 };
static int calls;

static long long three(long long a, long long b, long long c)
{
	calls++;
	return a * b - c;
}

static long long polynomial(long long x)
{
	static const long long c[] = { 5, -125, 30000000000LL, 775 };
	long long y = x * x;

	if (x < -1)
		return three(c[0], y, c[1]);
	y = ((c[3] * y + c[2]) * y + c[1]) * x + c[0];
	return y > 100 ? y - 4294967396LL : y;
}

static int order(long long a, long long b)
{
	return a < b ? -1 : a > b ? 1 : 0;
}

static unsigned long long wide(unsigned long long a, long long b, int n)
{
	while (n--)
		a = a * 3 + (b < 0 ? -b : b);
	return a;
}

struct big { int a[9]; char c; };

static struct big copy(struct big s, int i)
{
	struct big t = s;

	t.a[i & 7] += s.a[(i + 1) & 7];
	t.c++;
	return t;
}

static int sum(int a, int b, int c, int d)
{
	return a + 2 * b + 3 * c + 4 * d;
}

/* clean-ups of the stack between calls and in branches */
static int nested(int a, int b)
{
	int r = sum(a, b, sum(b, a, 1, 2), sum(a, a, sum(b, b, b, b), 5));

	if (r > 100)
		sum(1, 2, 3, 4);
	else
		r = sum(r, r, r, abs(-r));
	return r - sum(r, 1, 1, sum(1, r, 2, 3) & 15);
}

/* the parameter changes, and a pointer changes it as well */
static int again(int a, int b, int *p)
{
	int x = a + b, y;

	p = p ? p : &a;
	y = a;
	*p = 17;
	b = a - x;
	return a * 100 + b * 10 + y;
}

int main(void)
{
	struct big s = { { 1, 2, 3, 4, 5, 6, 7, 8, 9 }, 'k' };
	int i, z = 0;

	for (i = 0; i < 4; i++)
		printf("%lld ", polynomial(table[i]));
	printf("%d\n", calls);
	printf("%d %d %d %d\n", order(1, 2), order(-1, -4294967297LL), order(5, 5),
		order(4294967296LL, 1));
	printf("%llu %llu\n", wide(1, -1000000007LL, 9), wide(77, 3, 0));
	for (i = 0; i < 9; i++)
		s = copy(s, i);
	printf("%d %d %d %c\n", s.a[0], s.a[7], s.a[8], s.c);
	printf("%d %d\n", nested(1, 2), nested(-3, 1));
	printf("%d %d\n", again(3, 4, 0), again(3, 4, &z));
	return 0;
}
