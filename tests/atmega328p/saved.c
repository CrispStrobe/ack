/* Registers that a procedure must keep for its caller: across calls, across
   recursion, and across a longjmp that skips the code to restore them. */

#include <setjmp.h>
#include <stdio.h>

static jmp_buf env;
static int calls;

int next(int x)
{
	calls++;
	return x * 5 + 1;
}

/* Many ints and two longs are needed after each call. */
long many(int a, int b, int c, long d, int depth)
{
	int e = next(a), f = next(b), g = next(c);
	long h = d + next(e);
	int i;

	for (i = 0; i < 3; i++) {
		a += next(f) ^ g;
		b += next(g) - e;
		c ^= next(e) + f;
		h += next(a) + d;
		d ^= next(b) + (long) c * 3;
	}
	if (depth > 0)
		h ^= many(b, c, a, d, depth - 1);
	else if (depth < 0)
		longjmp(env, 1 + (next(a) & 7));
	return h + a + b + c + d + e + f + g;
}

/* Its values must survive the longjmp out of many(). */
int jumps(int a, int b, long c)
{
	int d = next(a) + 3, r;
	long e = c * 7;

	r = setjmp(env);
	if (r == 0)
		many(a, b, d, c, -1);
	return r * 1000 + (int) (a + b + c + d + e);
}

int main(void)
{
	int a = next(1), b = next(2), c = next(3), r;
	long s = 0;

	for (r = 0; r < 4; r++) {
		s = s * 3 + many(a, b, c, s, r);
		s += jumps(b + r, c, s & 1023);
		a += next(b);
	}
	printf("%d %d %d %ld %d\n", a, b, c, s, calls);
	return 42;
}
