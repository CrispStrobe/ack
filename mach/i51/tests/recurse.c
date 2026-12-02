/* Static frames (I51-PLAN M3.13, mach/i51/README section 4): what must
 * keep its frame -- recursion, direct, mutual and through a pointer --
 * keeps it, and a longjmp out of procedures that may have static frames
 * leaves them usable. Each part checks values a procedure keeps in its
 * locals across calls. (frames.c: static frames.) */
#include <setjmp.h>
#include "test.h"

/* recursion with a local array in each activation */
static int fact(int n)
{
	int keep[3];
	keep[0] = n;
	keep[2] = n * 2;
	if (n < 2)
		return 1;
	n = fact(n - 1);
	return keep[0] * n + keep[2] - keep[0] * 2;
}

static int odd(int n);
static int even(int n)
{
	int v[2];
	v[1] = n;
	return n == 0 ? 1 : odd(n - 1) && v[1] == n;
}
static int odd(int n)
{
	int v[2];
	v[0] = n;
	return n == 0 ? 0 : even(n - 1) && v[0] == n;
}

/* recursion through a function pointer */
static int (*via)(int);
static int down(int n)
{
	int w[2];
	w[0] = n;
	w[1] = n ? via(n - 1) : 0;
	return w[0] + w[1];
}

/* longjmp out of static frames, then use them again */
static jmp_buf jb;
static int d2(int n)
{
	int z[2];
	z[0] = n;
	if (n)
		longjmp(jb, 7);
	return z[0] + 1;
}
static int d1(int n)
{
	int y[2];
	y[0] = n * 5;
	return d2(n) + y[0];
}

int main(void)
{
	int r;

	if (fact(4) != 24)
		fail(1);
	if (!even(4) || even(3) || !odd(3))
		fail(2);
	via = down;
	if (down(3) != 6)
		fail(3);
	if ((r = setjmp(jb)) == 0)
	{
		d1(1);
		fail(4);
	}
	if (r != 7 || d1(0) != 1)
		fail(5);
	finished();
	return 0;
}
