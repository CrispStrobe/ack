/*
 * The sign of a difference, sum or negation of unsigned numbers, also when the
 * result would overflow as a signed number. The 68020 took it from a condition
 * that is wrong then.
 */
#include <stdio.h>

static const unsigned v[] = {
	0, 1, 5, 0x7fffffff, 0x80000000u, 0x80000001u, 0xffffffffu, 0x40000000
};
#define N (int)(sizeof v / sizeof v[0])

int upper(long long x) { return (int)(x >> 32); }

int minus_upper(unsigned a, unsigned b) { return upper((int)(a - b)); }
int plus_upper(unsigned a, unsigned b) { return upper((int)(a + b)); }
int neg_upper(unsigned a) { return upper((int)-a); }
int minus_below(unsigned a, unsigned b) { return (int)(a - b) < 0; }
int plus_above(unsigned a, unsigned b) { if ((int)(a + b) > 0) return 1; return 0; }
int neg_not_below(unsigned a) { if ((int)-a >= 0) return 1; return 0; }

int main(void)
{
	int i, j;

	for (i = 0; i < N; i++) {
		for (j = 0; j < N; j++)
			printf("%x%x%x%x ", minus_upper(v[i], v[j]) & 15,
				plus_upper(v[i], v[j]) & 15,
				minus_below(v[i], v[j]), plus_above(v[i], v[j]));
		printf("%x%x\n", neg_upper(v[i]) & 15, neg_not_below(v[i]));
	}
	return 0;
}
