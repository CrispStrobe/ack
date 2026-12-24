/* Two words are pushed with one instruction, the one in the lower register
 * first, also after the registers of a function were changed. And a constant
 * after the table of a switch. */
#include <stdio.h>

typedef long long L;

L g0 = 0x16dc8853d7LL;
L g[4] = { 3, 5000000000LL, 0x123456789aLL, -0x7000000000LL };
int seen, last[8];

L compare(int i, L a, L *p, L b)
{
	L t = (p[i & 3] ^ p[1]) | (g[2] | g[2]);

	p[i & 3] = t;
	return a >= p[1] - (g0 ^ (L)i) ? a : (L)(int)a;
}

int table(int i)
{
	switch (i) {
	case 0: return seen;
	case 1: seen += 2; break;
	case 2: seen *= 3; break;
	case 3: seen = 100; break;
	case 4: seen = last[2]; break;
	case 5: last[3] = seen; break;
	case 6: seen--;
	}
	return i;
}

long constant(void)
{
	return -69277;
}

long other(int i)
{
	last[i] = 333333;
	return last[i] + seen + 0x5a5a5a5;
}

int main(void)
{
	L r = compare(23, -0x950302f9000LL, g, 1);

	printf("%lx %lx\n", (long)(r >> 32), (long)r);
	r = compare(23, -0x9502f9000LL, g, 1);
	printf("%lx %lx\n", (long)(r >> 32), (long)r);
	printf("%d %d %ld %ld %d\n", table(1), table(2), constant(), other(3), table(5));
	return 0;
}
