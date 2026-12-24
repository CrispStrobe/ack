/* Values around the routines that take everything from the stack: calls
 * through a pointer, 64-bit arithmetic, and copies of a structure. */
#include <stdio.h>

typedef long long L;
typedef unsigned long long U;
struct three { int a, b, c; };
struct seven { char c[7]; };

int add(int a, int b) { return a + b; }
int sub(int a, int b) { return a - b; }
L wide(L a, int b) { return a * b - 1; }

int apply(int (*f)(int, int), int (*g)(int, int), int a, int b)
{
	int x = f(a, b) * 3, y = g(x, a) + x;

	return f(y, g(b, x)) - y;
}

L chain(L (*f)(L, int), L a, int b)
{
	L x = f(a, b), y = f(x + b, b + 1);

	return x / b + y % (b + 7) - (U)y / 1000 + x * y;
}

struct three copy(struct three *p, int i)
{
	struct three t = p[i];

	t.a += p[i ^ 1].c;
	p[i ^ 1] = t;
	t.b = p[i].b - t.b;
	return t;
}

int odd(struct seven *p, int i, int n)
{
	struct seven s;

	s = p[i];
	s.c[6] += n;
	p[!i] = s;
	return p[!i].c[6] * n + p[i].c[0];
}

int main(void)
{
	static struct three t[2] = { { 1, 2, 3 }, { 40, 50, 60 } };
	static struct seven o[2] = { "abcdef", "ghijkl" };
	int i;

	for (i = 1; i < 6; i++) {
		L c = chain(wide, 0x123456789LL * i - 0x300000000LL, i);
		struct three r = copy(t, i & 1);

		printf("%d %d %x %x ", apply(add, sub, i, 7 - i), apply(sub, add, i, i * i),
		    (int)(c >> 32), (int)c);
		printf("%d %d %d %d\n", r.a, r.b, r.c, odd(o, i & 1, i));
	}
	return 0;
}
