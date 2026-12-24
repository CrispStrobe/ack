/* What mach/arm/top/function.c does with a whole function. The values that it
 * must not know are volatile. */
#include <stdio.h>

static int wrong;
static int last;

static void same(const char *name, long a, long b)
{
	if (a != b) {
		wrong++;
		printf("%s: %ld, expected %ld\n", name, a, b);
	}
}

static const unsigned long values[] = {
	0, 1, 2, 3, 6, 7, 9, 10, 11, 99, 100, 101, 640, 641, 999, 1000, 12345, 65535,
	65536, 1000003, 0x7ffffffeUL, 0x7fffffffUL, 0x80000000UL, 0x80000001UL,
	0xfffffff5UL, 0xfffffff6UL, 0xfffffff9UL, 0xfffffffeUL, 0xffffffffUL
};
#define N (sizeof values / sizeof values[0])

#define UNSIGNED(n) { volatile unsigned long d = n; \
	same("quotient by " #n, u / n, u / d); same("remainder by " #n, u % n, u % d); }
#define SIGNED(n) { volatile long d = n; \
	same("quotient by " #n, i / n, i / d); same("remainder by " #n, i % n, i % d); }

static void division(unsigned long u)
{
	long i = (long) u;

	UNSIGNED(3) UNSIGNED(5) UNSIGNED(6) UNSIGNED(7) UNSIGNED(9) UNSIGNED(10)
	UNSIGNED(11) UNSIGNED(13) UNSIGNED(14) UNSIGNED(25) UNSIGNED(60)
	UNSIGNED(100) UNSIGNED(125) UNSIGNED(625) UNSIGNED(641) UNSIGNED(1000)
	UNSIGNED(3600) UNSIGNED(10000) UNSIGNED(86400) UNSIGNED(1000000)
	UNSIGNED(0x7fffffff) UNSIGNED(0x80000000) UNSIGNED(0xfffffff0)
	SIGNED(3) SIGNED(5) SIGNED(6) SIGNED(7) SIGNED(9) SIGNED(10) SIGNED(11)
	SIGNED(12) SIGNED(25) SIGNED(60) SIGNED(100) SIGNED(125) SIGNED(625)
	SIGNED(1000) SIGNED(3600) SIGNED(86400) SIGNED(1000000) SIGNED(0x7fffffff)
	SIGNED(-2) SIGNED(-3) SIGNED(-5) SIGNED(-7) SIGNED(-10) SIGNED(-100)
}

/* both results at once, and next to other values */
static int digits(unsigned long u, char *s)
{
	int n = 0;

	do
		s[n++] = '0' + u % 10;
	while ((u /= 10) != 0);
	s[n] = 0;
	return n;
}

/* A conditional instruction changes a copy, not the original. */
static int signs(long a, long b)
{
	int differ = (a < 0) != (b < 0);

	return a == b ? 100 : differ ? (a < b ? 1 : 2) : (a < b ? 3 : 4);
}

static int choose(int a, int b, int *p)
{
	int r = a > b ? a - b : b + a;

	if (a & 1)
		r += 7;
	if (b & 1) {
		r ^= 3;
		*p = r;
	}
	return a ? r : *p;
}

static unsigned char bytes[300];
static unsigned short halves[300];
static int words[12][12];

/* constants in inner and outer loops */
static long loops(int n)
{
	int i, j;
	long sum = 0;

	for (i = 0; i < n; i++) {
		bytes[i] = i * 7;
		halves[i] = i * 1000;
	}
	for (i = 0; i < 12; i++)
		for (j = 0; j < 12; j++)
			words[i][j] = i * 100000 + j;
	for (i = 0; i < 12; i++) {
		if (i == 5)
			continue;
		for (j = 11; j >= 0; j--) {
			if (words[j][i] % 3 == 0)
				break;
			sum += words[i][j] * words[j][i] + 123456;
		}
	}
	while (n--)
		sum = sum * 3 + bytes[n] + halves[n];
	return sum;
}

static int bits(unsigned long c)
{
	int k, n = 0;

	for (k = 0; k < 32; k++)
		c = c & 1 ? c >> 1 ^ 0xedb88320UL : c >> 1;
	while (c) {
		n += c & 1;
		c >>= 1;
	}
	return n;
}

static int unsigned_tests(unsigned long a, unsigned long b)
{
	return (a < b) + (a <= b) * 2 + (a > b) * 4 + (a >= b) * 8
		+ (a < b ? 16 : 0) + (a <= b ? 32 : 0) + (a > b ? 64 : 0)
		+ (a >= b ? 128 : 0);
}

/* R0 has the value of the && and is not always the constant 0. */
static int joined(int a, int b)
{
	volatile int zero = 9;

	b += (a && b);
	zero = 0;
	return b * 10 + zero;
}

/* One way to the end is a switch where all cases do the same. */
static int last_switch(int a)
{
	if (a) {
		last = joined(a, 1);
		switch (last) {
		case 7: ;
		case 900: ;
		case 5000: ;
		}
	} else
		last = joined(a, 2);
	return last + a;
}

/* no calls: parameters and locals without a frame */
static long leaf(int a, long b, short c, char d, int *p)
{
	int v[4];

	v[0] = a;
	v[1] = c;
	v[2] = d;
	v[3] = *p;
	*p = v[a & 3];
	return v[b & 3] + v[(a + 1) & 3] * 1000L + b;
}

static long long wide(long a, long long b)
{
	return b * 3 + a;
}

int main(void)
{
	char s[16];
	unsigned i, k;
	int x = 5, n = 0;

	for (i = 0; i < N; i++)
		division(values[i]);
	n = digits(4000000123UL, s);
	printf("%d %s\n", n, s);
	printf("%d %d %d %d %d\n", signs(-1, 1), signs(1, -1), signs(-2, -1),
		signs(2, 1), signs(3, 3));
	for (i = 0; i < 4; i++)
		for (k = 0; k < 4; k++)
			printf("%d ", choose(i, k, &x));
	printf("%d\n", x);
	printf("%ld %ld\n", loops(300), loops(1));
	printf("%d %d\n", bits(1), bits(0xffffffffUL));
	printf("%d %d %d\n", unsigned_tests(1, 0x80000000UL),
		unsigned_tests(0xffffffffUL, 1), unsigned_tests(7, 7));
	printf("%ld ", leaf(6, 70001, -3, 'x', &x));
	printf("%d %lld\n", x, wide(-5, 10000000000LL));
	printf("%d %d ", joined(1, 2), joined(0, 2));
	printf("%d %d\n", last_switch(1), last_switch(0));
	printf("%d wrong\n", wrong);
	return wrong != 0;
}
