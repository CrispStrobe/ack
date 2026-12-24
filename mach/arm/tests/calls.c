/* Entry and exit of functions: each keeps a different number of values in
 * registers, with and without local variables on the stack. */
#include <setjmp.h>
#include <stdio.h>

struct three { int a, b, c; };

static jmp_buf env;
static int depth;

static int none(int a, int b) { return a - b; }
static int one(int a) { return a < 2 ? a : one(a - 1) + one(a - 2); }
static int two(int a, int b) { none(a, b); return none(b, a) + a * b; }
static int three(int a, int b, int c)
{
	none(a, b); none(b, c); none(c, a);
	return none(a, c) + b;
}
static int four(int a, int b, int c, int d)
{
	three(a, b, c); three(b, c, d); three(c, d, a);
	return three(d, a, b) + c;
}
static int five(int a, int b, int c, int d, int e)
{
	four(a, b, c, d); four(b, c, d, e); four(c, d, e, a);
	return four(d, e, a, b) + c;
}
static int six(int a, int b, int c, int d, int e, int f)
{
	five(a, b, c, d, e); five(b, c, d, e, f); five(c, d, e, f, a);
	return five(d, e, f, a, b) - c;
}
static int seven(int a, int b, int c, int d, int e, int f, int g)
{
	six(a, b, c, d, e, f); six(b, c, d, e, f, g); six(c, d, e, f, g, a);
	return six(d, e, f, g, a, b) - c;
}

static int array(int a, int b)
{
	int v[5], i, sum = 0;

	for (i = 0; i < 5; i++)
		v[i] = none(a * i, b);
	for (i = 0; i < 5; i++)
		sum += none(v[i], i);
	return sum;
}

static long long wide(int a, int b)
{
	none(a, b);
	return (long long)none(a, b) * a;
}

static struct three make(int a, int b)
{
	struct three t;

	t.a = none(a, b);
	t.b = none(b, a);
	t.c = a + b;
	return t;
}

static int choose(int a, int b)
{
	if (a > b)
		return a & 127;
	if (a == b)
		return -b;
	none(a, b);
	return b >> 2;
}

static void jump(int a, int b)
{
	depth++;
	if (a == 0)
		longjmp(env, b);
	jump(a - 1, b);
	depth = -1000;
}

static int back(int a, int b)
{
	volatile int k = a;
	int r = setjmp(env);

	if (r == 0)
		jump(a, b);
	return r * 100 + k;
}

int main(void)
{
	int a = 11, b = 22, c = 33, d = 44, e = 55, f = 66;
	struct three t;

	printf("%d %d %d %d\n", none(9, 4), one(15), two(3, 4), three(5, 6, 7));
	printf("%d %d %d %d\n", four(1, 2, 3, 4), five(1, 2, 3, 4, 5),
		six(1, 2, 3, 4, 5, 6), seven(1, 2, 3, 4, 5, 6, 7));
	printf("%d %lld\n", array(7, 3), wide(100000, 7));
	t = make(30, 12);
	printf("%d %d %d\n", t.a, t.b, t.c);
	printf("%d %d %d\n", choose(200, 1), choose(5, 5), choose(1, 80));
	printf("%d %d\n", back(6, 3), depth);
	printf("%d %d %d %d %d %d\n", a, b, c, d, e, f);
	return 42;
}
