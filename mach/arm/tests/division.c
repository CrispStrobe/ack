/* 32-bit division in libem: quotients and remainders of all pairs of values
   near powers of two, compared with a division that uses only shifts. */
#include <stdio.h>

static unsigned long q, r;

static void slow(unsigned long a, unsigned long b)
{
	int i;

	q = r = 0;
	for (i = 31; i >= 0; i--) {
		int carry = (r >> 31) != 0;

		r = (r << 1) | ((a >> i) & 1);
		q <<= 1;
		if (carry || r >= b) {
			r -= b;
			q |= 1;
		}
	}
}

static unsigned long v[200];

/* Division by a constant power of two does not call the library. */
static int power2(long x)
{
	int bad = 0;

#define T(k) d = 1L << k; if (x / (1L << k) != x / d || x % (1L << k) != x % d) \
		{ bad++; printf("%ld / %ld\n", x, d); }
	volatile long d;

	T(1) T(2) T(3) T(4) T(5) T(6) T(7) T(8) T(9) T(10) T(11) T(12) T(13)
	T(14) T(15) T(16) T(17) T(18) T(19) T(20) T(21) T(22) T(23) T(24)
	T(25) T(26) T(27) T(28) T(29) T(30)
	return bad;
}

int main(void)
{
	int n = 0, i, j, k, bad = 0;

	for (i = 0; i < 32; i++)
		for (k = -1; k <= 1; k++)
			v[n++] = (1UL << i) + k;
	for (i = 1; i < 60; i++)
		v[n++] = i * 71582789UL + i * i;

	for (i = 0; i < n; i++)
		for (j = 0; j < n; j++) {
			unsigned long a = v[i], b = v[j], ua, ub, sq, sr;

			if (b == 0)
				continue;
			slow(a, b);
			if (a / b != q || a % b != r) {
				bad++;
				printf("%lu / %lu\n", a, b);
			}
			if (a == 0x80000000UL && b == 0xffffffffUL)
				continue;
			ua = (long) a < 0 ? -a : a;
			ub = (long) b < 0 ? -b : b;
			slow(ua, ub);
			sq = ((long) a < 0) != ((long) b < 0) ? -q : q;
			sr = (long) a < 0 ? -r : r;
			if ((unsigned long) ((long) a / (long) b) != sq
			    || (unsigned long) ((long) a % (long) b) != sr) {
				bad++;
				printf("%ld / %ld\n", (long) a, (long) b);
			}
		}
	for (i = 0; i < n; i++)
		bad += power2((long) v[i]);
	printf("%d values, %d wrong\n", n, bad);
	return bad != 0;
}
