/* Arguments that are pushed with one instruction: constants, values that are
 * used again, values of register variables, and the same value twice. */
#include <stdio.h>

static int calls;
static int data[8] = { 3, 1, 4, 1, 5, 9, 2, 6 };

static int mix(int a, int b, int c, int d, int e, int f, int g, int h)
{
	calls++;
	return a + 3 * b + 5 * c + 7 * d + 11 * e + 13 * f + 17 * g + 19 * h;
}

static int four(int a, int b, int c, int d)
{
	return a * 1000 + b * 100 + c * 10 + d;
}

static int two(int a, int b) { return 16 * a - b; }

static int registers(int n)
{
	register int i, r = 1, s = 2, t = 3;

	for (i = 0; i < n; i++) {
		r += mix(r, 1, s, 2, t, 3, i, 4);
		s ^= mix(i, i, r, r, 5, 5, s, s);
		t -= four(t, r & 15, 7, i) + four(1, 2, 3, 4);
	}
	return r ^ s ^ t;
}

static int computed(int *p, int k)
{
	int x = p[k], y = p[k + 1];

	return mix(x + y, x - y, x * y, x & y, p[0], p[k ^ 1], k, k + 1)
	     + four(p[1], x, y, x) + two(y, x) + two(x + 1, x + 1)
	     + two(two(1, 2), two(x, two(3, y)));
}

static int branches(int a, int b)
{
	return four(a > b ? a : b, a < b, a ? 5 : 6, 7) + two(a && b, a || b);
}

static int (*through)(int, int, int, int) = four;

static int longs(long long a, int b, long long c)
{
	return (int)(a * b - c);
}

int main(void)
{
	int i, sum = 0;

	printf("%d %d %d %d\n", registers(5), registers(1), four(1, 2, 3, 4), two(3, 4));
	for (i = 0; i < 6; i++)
		sum = 5 * sum + computed(data, i) + branches(i, 3) + through(i, 1, 2, i)
		    + longs(i, 3, 100) + longs(1LL << 33 | i, i, i);
	printf("%d %d\n", sum, calls);
	printf("%d %s %c %d %s %d\n", 1, "two", '3', data[2], "five", data[5]);
	return 0;
}
