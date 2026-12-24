/* The assembler needs a register to store in a global variable. It must not
 * be one that the calling function uses. */
#include <stdio.h>

typedef long long L;

L g0 = 5;

L swap(int i, L a, L *p, L b)
{
	L t = (b ^ g0) + (b & p[i & 3]);

	g0 ^= b;
	return (L)(unsigned)g0;
}

L keep(L a, L b)
{
	L t = b ^ g0, u;

	u = a + t;
	g0 = t;
	return (L)(unsigned)t + u;
}

int main(void)
{
	static L g[4] = { 1, 0x200000003LL, 0x400000005LL, -6 };
	int i, sum = 1, x = 3, y = 4, z = 5, v = 6;
	L r;

	for (i = 0; i < 4; i++) {
		r = swap(i, 7, g, 0x1234567890LL + i);
		sum = sum * 31 + (int)r + (int)(r >> 32);
		x += y; y += z; z += v; v += x;
		r = keep(r, 0x700000009LL - i);
		sum = sum * 31 + (int)r + (int)(r >> 32);
		printf("%d %d\n", i, sum);
	}
	printf("%d %d %d %d\n", x, y, z, v);
	printf("%d %d\n", (int)(g0 >> 32), (int)g0);
	return 0;
}
