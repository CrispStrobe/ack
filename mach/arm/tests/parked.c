/* Values that wait on the stack while something else is computed */
#include <stdio.h>

int calls;
int big[3000];

int next(int n) { calls++; return n + calls; }

int hms(int t) { return t % 60 + t / 60 % 60 * 2 + t / 3600 % 24 * 3; }

int choose(int a, int b, int c)
{
	return (a * 3 + b) * (a > b ? a - c : b > c ? c * 7 : a ^ b) - (a & b ? c : -c);
}

int nested(int a, int b, int c, int d)
{
	return ((a + b) * (c - d) + (a - c) * (b + d)) ^ ((a * d - (b && c ? b * c : d)) + ((a | c) - (b ^ d)) * (a + d));
}

int with_calls(int a, int b)
{
	int m = next(a > b ? b : a);

	return (a + b) * (next(a) - (b * m)) + (a - b);
}

int loop(int n)
{
	int i, s = 0;

	for (i = 1; i < n; i++)
		s += (i * 100 / n) * (i % 7) - (s > 500 ? i % 5 : s % 11) * (i & 1 ? 3 : i / 3);
	return s;
}

int full(int a, int b)
{
	register int p = a + 1, q = b + 2, r = a * b, s = a - b, t = a ^ b, u = a | b;
	int i;

	for (i = 0; i < 5; i++) {
		p += (q * r - s % (t * t + 1)) * (u > p ? q / (i + 1) : r % (i + 2));
		q ^= p; r += q; s -= r; t += s & 7; u = p - q;
		p &= 1023; q &= 255; r &= 511; s &= 127;
	}
	return p ^ q ^ r ^ s ^ t ^ u;
}

int far(int i, int n)
{
	big[2900] = n;
	big[i] = (big[2900] * 70001 + n * 12345) / ((big[2900] & 1023) + (n > 5 ? 100000 : 70000));
	return big[i] + big[2900] % 1000;
}

int main(void)
{
	static const int v[] = { 0, 1, -3, 17, 100, -777, 12345, 86399 };
	int i;

	for (i = 0; i < 8; i++) {
		int a = v[i], b = v[(i + 3) & 7], c = v[(i + 5) & 7];

		printf("%d %d %d ", hms(a < 0 ? -a : a), choose(a % 1000, b % 1000, c % 1000), nested(a % 100, b % 100, c % 100, 9));
		printf("%d %d ", with_calls(a % 100, b % 100), loop(a % 50));
		printf("%d %d %d\n", full(a % 10, b % 10), far(i * 300, a % 300), calls);
	}
	return 0;
}
