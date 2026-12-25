/* longjmp() gives its value to setjmp() and keeps the registers of the
 * functions that call the one with setjmp(). */
#include <setjmp.h>
#include <stdio.h>
static jmp_buf env;
static int leaf(int a) { return a * 3 + 1; }

static int busy(int n, int v)
{
	register int p = n * 7, q = n + 5, s = 0;
	int i;

	for (i = 0; i < 4; i++) {
		s += leaf(p) ^ q;
		p += q;
		q ^= i;
	}
	if (n == 0)
		longjmp(env, v);
	return busy(n - 1, v) + s + p + q;
}

static int plain(int n, int v)
{
	int r = setjmp(env);

	if (r)
		return r;
	busy(n, v);
	return -1;
}

int main(void)
{
	register int a = leaf(3), b = leaf(4), c = leaf(5), d = leaf(6);
	int i, t = 0;

	for (i = 0; i < 5; i++)
		t += plain(i, i + 2) * (a + i);
	printf("%d %d %d %d %d %d\n", a, b, c, d, t, plain(2, 0));
	return 0;
}
