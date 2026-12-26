/* long long to and from double and float. */
#include <stdio.h>

typedef long long L;
typedef unsigned long long U;

static const L v[] = {
	0, 1, -1, 5, -7, 3000000000LL, -3000000000LL, 16777217, -16777217, 33554435,
	0x7fffffffffffffffLL, -0x7fffffffffffffffLL - 1, 0x0020000000000001LL,
	-0x0020000000000003LL, 0x123456789abcdefLL, 0x4000004000000001LL,
	0x4000004000000000LL, -0x4000004000000001LL, 0x100000000LL, -0x100000000LL
};

static void put(L x) { printf(" %08x%08x", (unsigned)(x >> 32), (unsigned)x); }
static double to_double(L x) { return (double)x; }
static float to_float(L x) { return (float)x; }
static L from_double(double x) { return (L)x; }
static L from_float(float x) { return (L)x; }
static double u_to_double(U x) { return (double)x; }
static float u_to_float(U x) { return (float)x; }

/* The value, without a conversion to an integer of eight bytes */
static void show(double d)
{
	double high;

	if (d < 0) {
		printf(" -");
		d = -d;
	} else
		printf(" +");
	high = (double)(unsigned)(d / 4294967296.0);
	printf("%08x%08x", (unsigned)high, (unsigned)(d - high * 4294967296.0));
}

int main(void)
{
	static const double d[] = { 0.99, -0.99, 1.5, -1.5, 2147483648.75, -2147483649.75,
		4294967295.5, -4294967297.5, 1e15, -1e15, 9.2e18, -9.2e18 };
	int i;

	for (i = 0; i < (int)(sizeof v / sizeof v[0]); i++) {
		show(to_double(v[i]));
		show(to_float(v[i]));
		show(u_to_double((U)v[i] >> 1));
		show(u_to_float((U)v[i] >> 1));
		if (v[i] < 0x7fffff0000000000LL) {
			put(from_double(to_double(v[i])));
			put(from_float(to_float(v[i])));
		}
		printf("\n");
	}
	for (i = 0; i < (int)(sizeof d / sizeof d[0]); i++) {
		put(from_double(d[i]));
		put(from_float((float)d[i]));
		printf("\n");
	}
	return 0;
}
