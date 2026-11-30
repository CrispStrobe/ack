/* Integer arithmetic both compilers must agree on: 8/16/32-bit,
 * signed and unsigned division, shifts, arrays, structs, recursion. */
#include "bench.h"

struct pair { int a; unsigned char b; long c; };

static int fib(int n)
{
	return (n < 2) ? n : fib(n - 1) + fib(n - 2);
}

static unsigned int gcd(unsigned int a, unsigned int b)
{
	while (b)
	{
		unsigned int t = a % b;
		a = b;
		b = t;
	}
	return a;
}

static const int values[] = { 7, -7, 1000, -1000, 32767, -32768, 255, 3 };

int main(void)
{
	struct pair p;
	unsigned long acc = 1;
	int i;

	for (i = 0; i < 8; i++)
	{
		int v = values[i];
		OUT16(v / 3);
		OUT16(v % 3);
		OUT16(v >> 2);
		OUT16((unsigned int)v >> 3);
		OUT16((unsigned int)v * 13u);
	}
	for (i = 1; i <= 12; i++)
		acc *= i;
	OUT32(acc);
	OUT32(acc / 1000);
	OUT32(acc % 9973);
	OUT32((long)-123456 / 7);
	OUT32((long)-123456 % 7);
	OUT16(fib(15));
	OUT16(gcd(46368, 28657));
	OUT16(gcd(1071, 462));
	p.a = -5; p.b = 200; p.c = 70000;
	OUT16(p.a * p.b);
	OUT32(p.c << 3);
	OUT32(p.c >> 5);
	switch (IN() & 3)
	{
		case 0: OUT(0xa0); break;
		case 1: OUT(0xa1); break;
		case 2: OUT(0xa2); break;
		default: OUT(0xa3); break;
	}
	return 0;
}
