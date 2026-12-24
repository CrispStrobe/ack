/* ADD and SUB with a constant that takes two instructions, where the result is
 * in another register than the operand */
#include <stdio.h>

static long sums(register long a, register long b)
{
	register long c = a - 53016, d = b + 20223, e = a + 1000, f = c - 4660;

	if (c < d)
		e += f - 999;
	return (c ^ d) + (e ^ f) + a * 3 + b * 5;
}

static long next(const long *p, long n)
{
	const long *q = p + 5000;
	long k = n - 30000;

	return (q - p) + k * n + (k - 1234);
}

int main(void)
{
	static long v[2];

	printf("%ld %ld %ld\n", sums(1, 2), sums(100000, -7), sums(-99999, 65536));
	printf("%ld %ld\n", next(v, 3), next(v, 40000));
	return 0;
}
