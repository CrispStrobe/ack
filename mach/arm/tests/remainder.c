/* Remainders of divisions by a constant, and tests for multiples */
#include <stdio.h>

static unsigned sum;

static void add(int v) { sum = sum * 31 + v; }

#define SIGNED(d) add(x % d); add(x / d); add(x / d * 5 + x % d); \
	if (x % d == 0) n += d; if (x % d) n ^= d; add(x % -d)
#define PLAIN(d) add(u % d); add(u / d + u % d); add(u % d == 0)

int both(int x)
{
	unsigned u = x;
	int n = 0;

	SIGNED(2); SIGNED(3); SIGNED(4); SIGNED(5); SIGNED(6); SIGNED(7); SIGNED(8);
	SIGNED(9); SIGNED(10); SIGNED(12); SIGNED(14); SIGNED(17); SIGNED(24);
	SIGNED(28); SIGNED(31); SIGNED(60); SIGNED(100); SIGNED(256); SIGNED(512);
	SIGNED(1000); SIGNED(65535); SIGNED(65536); SIGNED(196608); SIGNED(0x7fffffff);
	PLAIN(2u); PLAIN(3u); PLAIN(7u); PLAIN(10u); PLAIN(24u); PLAIN(60u);
	PLAIN(100u); PLAIN(255u); PLAIN(65537u); PLAIN(0x60000000u); PLAIN(0x80000001u);
	return n;
}

int mixed(int a, int b, unsigned c)
{
	return a % 24 + b / 7 * 3 - c % 60 * (a % 10) + (b & 3) * (a % 2 == 0)
	    + (a % 8 != 0 ? b : a);
}

int evens(int n)
{
	int i, s = 0;

	for (i = -n; i < n; i++) {
		if (i % 2 == 0)
			s += i % 10;
		else if (i % 16)
			s ^= i;
	}
	return s;
}

int main(void)
{
	static int v[] = { 0, 1, -1, 2, -2, 3, 4, 7, 8, -8, 9, 10, 24, 59, 60, -60, 100,
	    255, 256, -256, 1000, 65535, 65536, 0x7fffffff, -0x7fffffff,
	    -0x7fffffff - 1, 1234567890, -1234567890 };
	int i;

	for (i = 0; i < 28; i++) {
		int n = both(v[i]);

		printf("%d %x %d\n", n, sum, mixed(v[i], v[27 - i], i * 1000003u));
	}
	printf("%d %d\n", evens(5), evens(1000));
	return 0;
}
