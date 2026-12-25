#include "test.h"

/* A remainder of a power of two that is only compared with 0, or that is
 * unsigned, is a bit mask. Other signed divisions by one are shifts on some
 * machines. The results are compared with those of a divisor that the compiler
 * does not know. */

#define ALL(X) X(2) X(4) X(8) X(64) X(256) X(4096) X(16384)

#define DEFINE(n) \
	int zero##n(int x) { return x % n == 0; } \
	int not##n(int x) { return x % n != 0; } \
	int jump##n(int x) { if (x % n) return 5; return 6; } \
	int skip##n(int x) { if (!(x % n)) return 7; return 8; } \
	int signed##n(int x) { return x % n; } \
	int divide##n(int x) { return x / n; } \
	int both##n(int x) { return x / n * 3 + x % n; } \
	unsigned unsigned##n(unsigned x) { return x % n; } \
	unsigned long long##n(unsigned long x) { return x % n; }
ALL(DEFINE)

int values[] = { 0, 1, 2, 3, 4, 5, 7, 8, 63, 64, 100, 255, 256, 4095, 4096,
	8192, 16384, 32767, -1, -2, -3, -4, -8, -63, -64, -256, -4096, -4097,
	-16384, -32767, -32767 - 1 };

#define CHECK(n) { volatile int d = n; int r = x % d; \
	if (zero##n(x) != (r == 0)) fail(n + 1); \
	if (not##n(x) != (r != 0)) fail(n + 2); \
	if (jump##n(x) != (r ? 5 : 6)) fail(n + 3); \
	if (skip##n(x) != (r ? 8 : 7)) fail(n + 4); \
	if (signed##n(x) != r) fail(n + 5); \
	if (unsigned##n(x) != (unsigned) x % (unsigned) d) fail(n + 6); \
	if (divide##n(x) != x / d) fail(n + 8); \
	if (both##n(x) != x / d * 3 + r) fail(n + 9); \
	if (long##n(x) != (unsigned long) x % (unsigned long) d) fail(n + 7); }

int main(void)
{
	int i;

	for (i = 0; i < sizeof values / sizeof values[0]; i++) {
		int x = values[i];

		ALL(CHECK)
	}
	finished();
}
