/* Loops with a variable that only counts, and tests with a known result. */
#include <stdio.h>

int calls;

static int touch(int n) { calls += n; return calls; }

int up(int x) { int i; for (i = 0; i < 8; i++) x = x * 3 + 1; return x; }
int by_three(int x) { int i; for (i = 2; i < 21; i += 3) x += x >> 1; return x; }
int inclusive(int x) { int i; for (i = -4; i <= 4; i++) x += x >> 2; return x; }
int not_equal(int x) { int i; for (i = 5; i != 9; i++) x ^= x << 1; return x; }
int once(int x) { int i = 7; do x += 5; while (++i < 3); return x; }
int never(int x) { int i; for (i = 9; i < 3; i++) x += 5; return x; }
int large(int x) { int i; for (i = 0; i < 1000; i++) x += x & 5; return x; }
int large_power(int x) { int i; for (i = 0; i < 1024; i++) x += x & 5; return x; }
int nested(int x) { int i, k; for (i = 0; i < 5; i++) for (k = 0; k < 6; k++) x += x & 7; return x; }
int used_inside(int x) { int i; for (i = 0; i < 8; i++) x = x * 3 + i; return x; }
int used_after(int x) { int i; for (i = 0; i < 8; i++) if ((x = x * 3 + 1) > 5000) break; return x + i; }
int left_early(int x) { int i; for (i = 0; i < 8; i++) if ((x = x * 3 + 1) > 5000) break; return x; }
int skipped(int x) { int i; for (i = 0; i < 12; i++) { if (x & 1) { x += 7; continue; } x = x / 2 + 9; } return x; }
int two_steps(int x) { int i; for (i = 0; i < 20; i++) { x += 3; if (x & 4) i++; } return x; }
int with_calls(int x) { int i; for (i = 0; i < 6; i++) x += touch(x & 3); return x; }
int again(int x) { int i; for (i = 0; i < 4; i++) x++; for (; i < 9; i++) x += 10; return x; }
int from_other(int x, int y) { int i = 0; if (y) i = 3; for (; i < 8; i++) x = x * 2 + 1; return x; }
int into(int x, int y) { int i = 0; if (y) goto inside; for (i = 0; i < 6; i++) { x += 2; inside: x *= 2; } return x; }
unsigned without_sign(unsigned x) { unsigned i; for (i = 0; i < 10; i++) x += x >> 3; return x; }
unsigned crc(const unsigned char *p, int n)
{
	unsigned c = 0xffffffffu;
	int k;

	while (n--) {
		c ^= *p++;
		for (k = 0; k < 8; k++)
			c = c & 1 ? c >> 1 ^ 0xedb88320u : c >> 1;
	}
	return ~c;
}

int main(void)
{
	static int (*const loops[])(int) = {
		up, by_three, inclusive, not_equal, once, never, large, large_power,
		nested, used_inside, used_after, left_early, skipped, two_steps,
		with_calls, again
	};
	static const int values[] = { 0, 1, 6, 77, 400 };
	unsigned i, k;

	for (i = 0; i < sizeof loops / sizeof *loops; i++) {
		for (k = 0; k < 5; k++)
			printf("%d ", loops[i](values[k]));
		printf("%d\n", calls);
	}
	for (k = 0; k < 5; k++)
		printf("%d %d %d %d %u\n", from_other(values[k], 0), from_other(values[k], 1),
		    into(values[k], 0), into(values[k], 1), without_sign(values[k]));
	printf("%x %x\n", crc((const unsigned char *) "123456789", 9), crc(0, 0));
	return 0;
}
