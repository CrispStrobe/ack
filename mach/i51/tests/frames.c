/* Static frames (I51-PLAN M3.13, mach/i51/README section 4): the linker
 * keeps a procedure's static variant only where no two activations can
 * be live at once and places the blocks so that procedures live at the
 * same time share no byte. Each part checks values a procedure keeps in
 * its locals across calls: siblings may share bytes but not with their
 * caller, varargs reach their arguments in place, and a chain deeper
 * than the idata blocks falls back to frames. (recurse.c: what must keep
 * frames.) */
#include <stdarg.h>
#include "test.h"

/* siblings: b() and c() may share bytes, not with a() */
static int b(int x)
{
	int t[4], i, s = 0;
	for (i = 0; i < 4; i++)
		t[i] = x + i;
	for (i = 0; i < 4; i++)
		s += t[i];
	return s;
}
static int c(int x)
{
	int u[4], i, s = 0;
	for (i = 0; i < 4; i++)
		u[i] = x * i;
	for (i = 0; i < 4; i++)
		s += u[i];
	return s;
}
static int a(int x)
{
	int mine[3], r;
	mine[0] = x;
	mine[1] = x + 1;
	mine[2] = x + 2;
	r = b(x) + c(x);
	r += b(mine[1]) - c(mine[2]);
	return r + mine[0] + mine[1] + mine[2];
}

/* varargs: the arguments stay where the caller pushed them */
static int sum(int n, ...)
{
	va_list ap;
	int s = 0, buf[2];
	va_start(ap, n);
	while (n--)
	{
		buf[0] = va_arg(ap, int);
		s += buf[0];
	}
	va_end(ap);
	return s;
}

/* a chain deeper than the idata blocks (48 bytes at most): each level
 * keeps eight words, and the deepest no longer fit */
static int l4(int x)
{
	int p = x, q = x ^ 3, r = x | 8, s = x & 5, t = x << 2, u = x >> 1, v = ~x, w = -x;
	return x + (p + q + r + s + t + u + v + w == x + (x ^ 3) + (x | 8) + (x & 5) + 4 * x + x / 2 - 1);
}
static int l3(int x)
{
	int p = x * 3, q = x + 7, r = x - 2, s = x * x, t = 9, u = p + q, v = r * 2, w = s - t;
	int z = l4(x + 1);
	return z + (u + v + w == 4 * x + 7 + 2 * x - 4 + x * x - 9) - 1 + (p != q || r != s || t);
}
static int l2(int x)
{
	int p = x + 1, q = p * 2, r = q - x, s = r * r, t = s % 7, u = t + p, v = u - q, w = v * 3;
	int z = l3(x + 1);
	return z + p + q + r + s + t + u + v + w - (p + q + r + s + t + u + v + w);
}
static int l1(int x)
{
	int p = 1, q = 2, r = 3, s = 4, t = 5, u = 6, v = 7, w = x;
	int z = l2(x + 1);
	return z + p * q * r * s * t * u * v - 5040 + w - x;
}

int main(void)
{
	if (a(3) != 40)
		fail(1);
	if (sum(4, 10, 20, 30, 40) != 100 || sum(0) != 0)
		fail(2);
	if (l1(1) != 5)
		fail(3);
	finished();
	return 0;
}
